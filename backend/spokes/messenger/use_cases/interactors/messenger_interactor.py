import hashlib
import hmac
import os
from typing import Any

from fastapi import HTTPException

from ...domain.constants.messenger_constants import (
    EMPTY_DIRECT_NAME,
    MAX_PAGE_SIZE,
    MEMBERS_REFRESH_SECONDS,
    POLL_IDLE_SECONDS,
    POLL_OPEN_SECONDS,
    PREVIEW_LENGTH,
    REACTION_ORDER,
    SYNC_EVENT_LIMIT,
    UNKNOWN_MEMBER_NAME,
)
from ..dtos.messenger_dto import (
    CreateGroupRequest,
    InviteMembersRequest,
    MessengerAck,
    MessengerBootstrap,
    MessengerLastMessage,
    MessengerMember,
    MessengerMessage,
    MessengerMessagePage,
    MessengerPolling,
    MessengerReactionSummary,
    MessengerReadState,
    MessengerReply,
    MessengerRoom,
    MessengerSync,
    MessengerTyping,
    RoomSettingsRequest,
    SendMessageRequest,
)
from ..ports.messenger_input_port import MessengerInputPort
from ..ports.messenger_repository_port import MessengerRepositoryPort

# 한 번의 동기화에서 읽음 위치를 다시 보내는 방의 최대 수(나머지는 다음 동기화에서)
READ_ROOMS_PER_SYNC = 10
MEMBER_KEY_LENGTH = 24


class MessengerInteractor(MessengerInputPort):
    """Use case: HEYMUGANG TEAM 메신저(OWNER·ADMIN 전용).

    - 요청자는 Facade 가 인증한 회원 UUID 이고, 권한·참여 여부는 DB 함수가 매번 다시 확인합니다.
    - 응답에는 회원 UUID·이메일·본명을 담지 않고, 서버 비밀값으로 만든 불투명 키(member_key)와 표시 이름만 담습니다.
    - 화면에 필요한 모양(방 이름, 미리보기, 반응 묶음, 읽지 않은 수 합계)은 여기서 만듭니다.
    """

    def __init__(self, repository: MessengerRepositoryPort):
        self.repository = repository

    # 회원 키
    @staticmethod
    def member_key(user_id: str) -> str:
        secret = os.getenv("ACTIVITY_HASH_SECRET") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or ""
        if not secret:
            raise HTTPException(503, "메신저 서버 설정을 확인해 주세요.")
        digest = hmac.new(secret.encode(), f"messenger:{user_id}".encode(), hashlib.sha256).hexdigest()
        return digest[:MEMBER_KEY_LENGTH]

    async def _member_ids(self, member: str, keys: list[str]) -> list[str]:
        by_key = {self.member_key(str(row["user_id"])): str(row["user_id"]) for row in await self.repository.staff(member)}
        ids = []
        for key in dict.fromkeys(keys):
            if key not in by_key:
                raise HTTPException(422, "초대할 수 없는 팀원이 포함되어 있습니다.")
            ids.append(by_key[key])
        return ids

    async def _names(self, member: str, ids: set[str], known: dict[str, dict[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
        names = dict(known or {})
        missing = sorted(user_id for user_id in ids if user_id and user_id not in names)
        for row in await self.repository.profiles(member, missing):
            names[str(row["user_id"])] = row
        return names

    @staticmethod
    def _name(names: dict[str, dict[str, Any]], user_id: str | None) -> str:
        row = names.get(user_id or "")
        return str(row.get("display_name") or UNKNOWN_MEMBER_NAME) if row else UNKNOWN_MEMBER_NAME

    # 화면 모양 만들기
    def _members(self, staff: list[dict[str, Any]], seats: list[dict[str, Any]] | None) -> list[MessengerMember]:
        online = {str(row.get("character_key")) for row in seats or [] if row.get("online") is True}
        return [
            MessengerMember(
                member_key=self.member_key(str(row["user_id"])),
                display_name=str(row.get("display_name") or UNKNOWN_MEMBER_NAME),
                character_key=row.get("character_key"),
                role=str(row.get("role")),
                online=row.get("character_key") in online,
            )
            for row in staff
        ]

    @staticmethod
    def _room_ids(rows: list[dict[str, Any]]) -> set[str]:
        ids: set[str] = set()
        for row in rows:
            ids.update(str(user_id) for user_id in row.get("member_ids") or [])
            if row.get("last_sender_id"):
                ids.add(str(row["last_sender_id"]))
        return ids

    def _room(self, member: str, row: dict[str, Any], names: dict[str, dict[str, Any]]) -> MessengerRoom:
        member_ids = [str(user_id) for user_id in row.get("member_ids") or []]
        if row["kind"] == "direct":
            others = [user_id for user_id in member_ids if user_id != member]
            name = self._name(names, others[0]) if others else EMPTY_DIRECT_NAME
        else:
            name = str(row.get("name") or "")
        last = None
        if row.get("last_message_id") is not None:
            sender = row.get("last_sender_id")
            last = MessengerLastMessage(
                message_id=int(row["last_message_id"]),
                sender_key=self.member_key(str(sender)) if sender else None,
                sender_name=self._name(names, sender),
                preview=str(row.get("last_body") or "")[:PREVIEW_LENGTH],
                deleted=row.get("last_deleted") is True,
            )
        return MessengerRoom(
            room_id=str(row["room_id"]),
            kind=row["kind"],
            name=name,
            member_keys=[self.member_key(user_id) for user_id in member_ids],
            pinned=row.get("pinned") is True,
            muted=row.get("muted") is True,
            unread_count=int(row.get("unread_count") or 0),
            last_message=last,
            last_message_at=row["last_message_at"],
            joined_at=row["joined_at"],
        )

    @staticmethod
    def _sorted_rooms(rooms: list[MessengerRoom]) -> list[MessengerRoom]:
        # 전체 팀 방 → 상단 고정 → 최근 대화 순
        return sorted(rooms, key=lambda room: (room.kind != "team", not room.pinned, -room.last_message_at.timestamp()))

    @staticmethod
    def _unread_total(rooms: list[MessengerRoom]) -> int:
        return sum(room.unread_count for room in rooms if not room.muted)

    @staticmethod
    def _message_ids(rows: list[dict[str, Any]]) -> set[str]:
        ids: set[str] = set()
        for row in rows:
            for key in ("sender_id", "reply_sender_id"):
                if row.get(key):
                    ids.add(str(row[key]))
            for group in row.get("reactions") or []:
                ids.update(str(user_id) for user_id in group.get("user_ids") or [])
        return ids

    def _message(self, member: str, row: dict[str, Any], names: dict[str, dict[str, Any]]) -> MessengerMessage:
        sender = str(row["sender_id"]) if row.get("sender_id") else None
        reply = None
        if row.get("reply_to_id") is not None:
            visible = row.get("reply_visible") is True
            reply = MessengerReply(
                message_id=int(row["reply_to_id"]),
                visible=visible,
                sender_name=self._name(names, row.get("reply_sender_id")) if visible else "",
                preview=str(row.get("reply_body") or "")[:PREVIEW_LENGTH] if visible else "",
                deleted=row.get("reply_deleted") is True,
            )
        groups = {str(group.get("reaction")): [str(u) for u in group.get("user_ids") or []] for group in row.get("reactions") or []}
        reactions = [
            MessengerReactionSummary(
                reaction=reaction,
                count=len(groups[reaction]),
                member_keys=[self.member_key(user_id) for user_id in groups[reaction]],
                member_names=[self._name(names, user_id) for user_id in groups[reaction]],
                reacted_by_me=member in groups[reaction],
            )
            for reaction in REACTION_ORDER if groups.get(reaction)
        ]
        profile = names.get(sender or "") or {}
        return MessengerMessage(
            message_id=int(row["message_id"]),
            room_id=str(row["room_id"]),
            client_message_id=str(row["client_message_id"]),
            sender_key=self.member_key(sender) if sender else None,
            sender_name=self._name(names, sender),
            sender_character_key=profile.get("character_key"),
            mine=sender == member,
            body=str(row.get("body") or ""),
            created_at=row["created_at"],
            edited_at=row.get("edited_at"),
            deleted=row.get("deleted") is True,
            reply_to=reply,
            reactions=reactions,
        )

    async def _messages(self, member: str, ids: list[int]) -> list[MessengerMessage]:
        rows = await self.repository.get_messages(member, ids)
        names = await self._names(member, self._message_ids(rows))
        return [self._message(member, row, names) for row in sorted(rows, key=lambda row: int(row["message_id"]))]

    async def _one_message(self, member: str, message_id: int) -> MessengerMessage:
        messages = await self._messages(member, [message_id])
        if not messages:
            raise HTTPException(404, "메시지를 찾을 수 없습니다.")
        return messages[0]

    async def _rooms(self, member: str) -> list[MessengerRoom]:
        rows = await self.repository.rooms(member)
        names = await self._names(member, self._room_ids(rows))
        return self._sorted_rooms([self._room(member, row, names) for row in rows])

    async def _one_room(self, member: str, room_id: str) -> MessengerRoom:
        for room in await self._rooms(member):
            if room.room_id == room_id:
                return room
        raise HTTPException(404, "참여 중인 대화방이 아닙니다.")

    async def _read_states(self, member: str, room_id: str) -> list[MessengerReadState]:
        return [
            MessengerReadState(
                room_id=room_id,
                member_key=self.member_key(str(row["user_id"])),
                last_read_message_id=int(row.get("last_read_message_id") or 0),
            )
            for row in await self.repository.room_members(member, room_id)
        ]

    # 유스케이스
    async def bootstrap(self, member: str) -> MessengerBootstrap:
        # 시작 위치를 먼저 잡고 방 목록을 읽어, 그 사이의 변경도 다음 동기화에서 받습니다.
        start = await self.repository.sync(member, -1, 1)
        staff = await self.repository.staff(member)
        rows = await self.repository.rooms(member)
        names = await self._names(member, self._room_ids(rows), {str(row["user_id"]): row for row in staff})
        rooms = self._sorted_rooms([self._room(member, row, names) for row in rows])
        return MessengerBootstrap(
            me=self.member_key(member),
            members=self._members(staff, await self.repository.presence_seats()),
            rooms=rooms,
            unread_total=self._unread_total(rooms),
            cursor=int(start.get("cursor") or 0),
            polling=MessengerPolling(
                open_seconds=POLL_OPEN_SECONDS,
                idle_seconds=POLL_IDLE_SECONDS,
                members_refresh_seconds=MEMBERS_REFRESH_SECONDS,
            ),
        )

    async def sync(self, member: str, cursor: int, presence: bool) -> MessengerSync:
        data = await self.repository.sync(member, cursor, SYNC_EVENT_LIMIT)
        members = None
        if presence:
            members = self._members(await self.repository.staff(member), await self.repository.presence_seats())
        empty = MessengerSync(
            cursor=int(data.get("cursor") or 0), reset=data.get("reset") is True, has_more=False,
            messages=[], reads=[], rooms=[], removed_room_ids=[], typing=[], unread_total=None, members=members,
        )
        if empty.reset:
            return empty
        events = [event for event in data.get("events") or [] if isinstance(event, dict)]
        typing = [
            MessengerTyping(room_id=str(row["room_id"]), member_key=self.member_key(str(row["user_id"])))
            for row in data.get("typing") or [] if isinstance(row, dict)
        ]
        affected = list(dict.fromkeys(str(event["room_id"]) for event in events))
        message_ids = list(dict.fromkeys(
            int(event["message_id"]) for event in events if event.get("kind") == "message" and event.get("message_id") is not None
        ))
        read_rooms = list(dict.fromkeys(str(event["room_id"]) for event in events if event.get("kind") == "read"))
        rooms: list[MessengerRoom] = []
        removed: list[str] = []
        unread_total = None
        if affected:
            all_rooms = await self._rooms(member)
            present = {room.room_id for room in all_rooms}
            rooms = [room for room in all_rooms if room.room_id in affected]
            removed = [room_id for room_id in affected if room_id not in present]
            unread_total = self._unread_total(all_rooms)
            read_rooms = [room_id for room_id in read_rooms if room_id in present]
        reads: list[MessengerReadState] = []
        for room_id in read_rooms[:READ_ROOMS_PER_SYNC]:
            reads += await self._read_states(member, room_id)
        return empty.model_copy(update={
            "has_more": data.get("has_more") is True,
            "messages": await self._messages(member, message_ids),
            "reads": reads,
            "rooms": rooms,
            "removed_room_ids": removed,
            "typing": typing,
            "unread_total": unread_total,
        })

    async def list_messages(self, member: str, room_id: str, before: int | None, limit: int) -> MessengerMessagePage:
        limit = max(1, min(limit, MAX_PAGE_SIZE - 1))
        ids = await self.repository.list_messages(member, room_id, before, limit + 1)
        return MessengerMessagePage(messages=await self._messages(member, ids[:limit]), has_more=len(ids) > limit)

    async def send_message(self, member: str, room_id: str, data: SendMessageRequest) -> MessengerMessage:
        message_id = await self.repository.send_message(
            member, room_id, str(data.client_message_id), data.body, data.reply_to_id
        )
        return await self._one_message(member, message_id)

    async def edit_message(self, member: str, message_id: int, body: str) -> MessengerMessage:
        await self.repository.edit_message(member, message_id, body)
        return await self._one_message(member, message_id)

    async def delete_message(self, member: str, message_id: int) -> MessengerMessage:
        await self.repository.delete_message(member, message_id)
        return await self._one_message(member, message_id)

    async def toggle_reaction(self, member: str, message_id: int, reaction: str) -> MessengerMessage:
        await self.repository.toggle_reaction(member, message_id, reaction)
        return await self._one_message(member, message_id)

    async def mark_read(self, member: str, room_id: str, message_id: int) -> MessengerAck:
        await self.repository.mark_read(member, room_id, message_id)
        return MessengerAck(ok=True)

    async def set_typing(self, member: str, room_id: str) -> MessengerAck:
        await self.repository.set_typing(member, room_id)
        return MessengerAck(ok=True)

    async def read_states(self, member: str, room_id: str) -> list[MessengerReadState]:
        return await self._read_states(member, room_id)

    async def create_group(self, member: str, data: CreateGroupRequest) -> MessengerRoom:
        ids = [user_id for user_id in await self._member_ids(member, data.member_keys) if user_id != member]
        if not ids:
            raise HTTPException(422, "함께할 팀원을 한 명 이상 골라 주세요.")
        room_id = await self.repository.create_group(member, data.name, ids)
        return await self._one_room(member, room_id)

    async def open_direct(self, member: str, member_key: str) -> MessengerRoom:
        ids = await self._member_ids(member, [member_key])
        if ids[0] == member:
            raise HTTPException(422, "나와의 1:1 대화는 만들 수 없습니다.")
        room_id = await self.repository.open_direct(member, ids[0])
        return await self._one_room(member, room_id)

    async def rename_room(self, member: str, room_id: str, name: str) -> MessengerRoom:
        await self.repository.rename_room(member, room_id, name)
        return await self._one_room(member, room_id)

    async def invite_members(self, member: str, room_id: str, data: InviteMembersRequest) -> MessengerRoom:
        await self.repository.add_members(member, room_id, await self._member_ids(member, data.member_keys))
        return await self._one_room(member, room_id)

    async def leave_room(self, member: str, room_id: str) -> MessengerAck:
        await self.repository.leave_room(member, room_id)
        return MessengerAck(ok=True)

    async def update_settings(self, member: str, room_id: str, data: RoomSettingsRequest) -> MessengerRoom:
        await self.repository.set_setting(member, room_id, data.pinned, data.muted)
        return await self._one_room(member, room_id)
