import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import unquote

import httpx

# 테스트 전용: 메신저 DB 함수(backend/migrations/20261226_team_messenger.sql)와 비공개 버킷을 메모리로 흉내 냅니다.
# 운영 코드에서 import 하지 않습니다. 규칙(권한·참여 시각·중복 방지·본인만 수정)은 SQL 과 같게 유지합니다.
# 규칙 위반은 ValueError(메시지) 로 던지고, FakeSupabase 가 PostgREST 처럼 400 P0001 로 돌려줍니다.
REACTIONS = ("heart", "thumbs_up", "thumbs_down", "laugh", "exclamation", "question")
CONTENT_TYPES = {
    "image/png", "image/jpeg", "image/gif", "image/webp", "application/pdf", "text/plain", "text/csv", "application/zip",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}
TYPING_SECONDS = 6
CURSOR_LAG_SECONDS = 2
MAX_PINS = 20
BUCKET = "messenger-attachments"


class FakeMessengerDb:

    def __init__(self, profiles: dict[str, dict[str, Any]]):
        self.profiles = profiles
        self.clock = datetime(2026, 12, 26, 9, 0, tzinfo=timezone.utc)
        self.team_id = str(uuid.uuid4())
        self.started_at = self.clock
        self.rooms: dict[str, dict[str, Any]] = {
            self.team_id: {"id": self.team_id, "kind": "team", "name": "HEYMUGANG TEAM", "direct_key": None,
                           "last_message_at": self.clock},
        }
        self.members: dict[tuple[str, str], dict[str, Any]] = {}
        self.messages: dict[int, dict[str, Any]] = {}
        self.reads: dict[tuple[str, str], int] = {}
        self.reactions: list[dict[str, Any]] = []
        self.settings: dict[tuple[str, str], dict[str, bool]] = {}
        self.typing: dict[tuple[str, str], datetime] = {}
        self.attachments: dict[str, dict[str, Any]] = {}
        self.pins: dict[int, dict[str, Any]] = {}
        self.mentions: dict[int, list[str]] = {}
        self.events: list[dict[str, Any]] = []
        self.calls: list[str] = []
        self.objects: dict[str, bytes] = {}
        self.storage_calls: list[str] = []
        # 마이그레이션 2단계: 기존 OWNER·ADMIN(임시 비밀번호 상태 포함)은 서비스 시작 시각부터 전체 팀 방 구성원
        self.roles: dict[str, bool] = {}
        for user_id, row in profiles.items():
            self.roles[user_id] = row["role"] in ("owner", "admin")
            if self.roles[user_id]:
                self.members[(self.team_id, user_id)] = {"room_id": self.team_id, "user_id": user_id,
                                                         "joined_at": self.started_at, "left_at": None}

    # 시간: 호출마다 조금씩 흐르고, 테스트가 advance 로 앞당길 수 있습니다.
    def now(self) -> datetime:
        self.clock += timedelta(milliseconds=1)
        return self.clock

    def advance(self, seconds: float) -> None:
        self.clock += timedelta(seconds=seconds)

    def install(self, fake: Any) -> None:
        for name in dir(self):
            if name.startswith("rpc_"):
                function_name = name.removeprefix("rpc_")
                handler = getattr(self, name)

                def call(body: dict[str, Any], handler=handler, function_name=function_name) -> Any:
                    self.calls.append(function_name)
                    self.reconcile()
                    return handler(body)

                setattr(fake, f"_rpc_{function_name}", call)
        original = fake.handle

        def handle(request: httpx.Request) -> httpx.Response:
            if request.url.path.startswith("/storage/v1/"):
                return self.storage(request)
            return original(request)

        # FakeSupabase 의 요청 처리기를 이 인스턴스에서만 바꿔 Storage 요청을 받습니다.
        fake.handle = handle

    # 비공개 버킷(Storage REST)
    def storage(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/storage/v1/")
        self.storage_calls.append(f"{request.method} {path}")
        prefix = f"object/{BUCKET}"
        if request.method == "DELETE" and path == prefix:
            for key in json.loads(request.content).get("prefixes", []):
                self.objects.pop(key, None)
            return httpx.Response(200, json=[])
        if not path.startswith(prefix + "/"):
            return httpx.Response(400, json={"error": "bucket"})
        key = unquote(path.removeprefix(prefix + "/"))
        if request.method == "POST":
            if key in self.objects:
                return httpx.Response(409, json={"error": "Duplicate"})
            self.objects[key] = request.content
            return httpx.Response(200, json={"Key": f"{BUCKET}/{key}"})
        if request.method == "GET":
            if key not in self.objects:
                return httpx.Response(400, json={"error": "not_found"})
            return httpx.Response(200, content=self.objects[key])
        return httpx.Response(405)

    # 트리거 messenger_profile_role 흉내: 역할이 OWNER·ADMIN 으로 바뀌면 지금 합류, 해제되면 모든 방에서 나감
    def reconcile(self) -> None:
        for user_id, row in self.profiles.items():
            staff = row["role"] in ("owner", "admin")
            was = self.roles.get(user_id, False)
            if staff and not was:
                current = self.members.get((self.team_id, user_id))
                if current is None or current["left_at"] is not None:
                    self._join(self.team_id, user_id)
            elif was and not staff:
                for member_row in self.members.values():
                    if member_row["user_id"] == user_id and member_row["left_at"] is None:
                        member_row["left_at"] = self.now()
                        self._event(member_row["room_id"], "room", actor=user_id)
                self.typing = {k: v for k, v in self.typing.items() if k[1] != user_id}
            self.roles[user_id] = staff

    # 도우미
    def _event(self, room: str, kind: str, message: int | None = None, actor: str | None = None) -> None:
        self.events.append({"id": len(self.events) + 1, "room_id": room, "kind": kind, "message_id": message,
                            "actor_id": actor, "created_at": self.now()})

    def is_staff(self, member: str | None) -> bool:
        row = self.profiles.get(member or "")
        return bool(row and row["role"] in ("owner", "admin") and row["login_allowed"] and not row["must_change_password"])

    def _staff(self, member: str) -> None:
        if not self.is_staff(member):
            raise ValueError("not_staff")

    def _active(self, room: str, member: str) -> dict[str, Any] | None:
        row = self.members.get((room, member))
        return row if row and row["left_at"] is None else None

    def _join(self, room: str, member: str) -> None:
        self.members[(room, member)] = {"room_id": room, "user_id": member, "joined_at": self.now(), "left_at": None}
        self._event(room, "room", actor=member)

    def _member(self, member: str, room: str) -> datetime:
        self._staff(member)
        row = self._active(room, member)
        if row is None:
            # 전체 팀 방 행이 없거나 나간 상태면 지금 시각부터 합류(이전 기록 복구 없음)
            if room != self.team_id:
                raise ValueError("not_member")
            self._join(room, member)
            row = self.members[(room, member)]
        return row["joined_at"]

    def _visible(self, member: str, message: int) -> dict[str, Any]:
        self._staff(member)
        row = self.messages.get(message)
        joined = self._active(row["room_id"], member) if row else None
        if not row or not joined or row["created_at"] < joined["joined_at"]:
            raise ValueError("not_found")
        return row

    def _body(self, value: Any, allow_empty: bool) -> str:
        body = str(value or "").strip(" \t\r\n")
        if len(body) > 4000 or (not body and not allow_empty):
            raise ValueError("invalid")
        return body

    def _attachment(self, message_id: int) -> dict[str, Any] | None:
        return next((a for a in self.attachments.values() if a["message_id"] == message_id), None)

    def _valid_mentions(self, member: str, room: str, mentions: list[str] | None) -> list[str]:
        return sorted({x for x in mentions or [] if x != member and self._active(room, x) and self.is_staff(x)})

    def _unread(self, member: str, room: str) -> tuple[int, int]:
        joined = self.members[(room, member)]["joined_at"]
        last = self.reads.get((room, member), 0)
        unread = [m for m in self.messages.values()
                  if m["room_id"] == room and m["created_at"] >= joined and m["deleted_at"] is None and m["id"] > last]
        return (sum(1 for m in unread if m["sender_id"] != member),
                sum(1 for m in unread if member in self.mentions.get(m["id"], [])))

    def _member_ids(self, room: str) -> list[str]:
        rows = [r for r in self.members.values() if r["room_id"] == room and r["left_at"] is None and self.is_staff(r["user_id"])]
        return [r["user_id"] for r in sorted(rows, key=lambda r: r["joined_at"])]

    # DB 함수
    def rpc_messenger_staff(self, body: dict[str, Any]) -> list[dict[str, Any]]:
        self._staff(body["member"])
        rows = [p for p in self.profiles.values() if self.is_staff(p["user_id"])]
        rows.sort(key=lambda p: (p["role"] != "owner", p["display_name"]))
        return [{k: p.get(k) for k in ("user_id", "display_name", "character_key", "role")} for p in rows]

    def rpc_messenger_profiles(self, body: dict[str, Any]) -> list[dict[str, Any]]:
        self._staff(body["member"])
        return [{k: self.profiles[i].get(k) for k in ("user_id", "display_name", "character_key")}
                for i in body["ids"] if i in self.profiles]

    def rpc_messenger_rooms_for(self, body: dict[str, Any]) -> list[dict[str, Any]]:
        member = body["member"]
        self._member(member, self.team_id)
        result = []
        for (room, user), row in list(self.members.items()):
            if user != member or row["left_at"] is not None:
                continue
            visible = [m for m in self.messages.values() if m["room_id"] == room and m["created_at"] >= row["joined_at"]]
            last = max(visible, key=lambda m: m["id"]) if visible else None
            setting = self.settings.get((room, member), {})
            last_file = self._attachment(last["id"]) if last and last["deleted_at"] is None else None
            pins = sorted(
                (p for p in self.pins.values() if p["room_id"] == room
                 and self.messages[p["message_id"]]["created_at"] >= row["joined_at"]
                 and self.messages[p["message_id"]]["deleted_at"] is None),
                key=lambda p: p["pinned_at"], reverse=True,
            )
            unread, mentioned = self._unread(member, room)
            result.append({
                "room_id": room, "kind": self.rooms[room]["kind"], "name": self.rooms[room]["name"],
                "joined_at": row["joined_at"].isoformat(), "pinned": setting.get("pinned", False),
                "muted": setting.get("muted", False),
                "last_message_at": self.rooms[room]["last_message_at"].isoformat(),
                "last_message_id": last["id"] if last else None, "last_sender_id": last["sender_id"] if last else None,
                "last_body": (last["body"][:120] if last["deleted_at"] is None else "") if last else None,
                "last_deleted": bool(last and last["deleted_at"]),
                "last_attachment_name": last_file["file_name"] if last_file else None,
                "unread_count": unread, "mention_count": mentioned, "member_ids": self._member_ids(room) or None,
                "pins": [{
                    "message_id": p["message_id"], "sender_id": self.messages[p["message_id"]]["sender_id"],
                    "body": self.messages[p["message_id"]]["body"][:200],
                    "attachment_name": (self._attachment(p["message_id"]) or {}).get("file_name"),
                    "pinned_by": p["pinned_by"], "pinned_at": p["pinned_at"].isoformat(),
                } for p in pins],
            })
        return result

    def rpc_messenger_room_members(self, body: dict[str, Any]) -> list[dict[str, Any]]:
        self._member(body["member"], body["room"])
        room = body["room"]
        return [{"user_id": u, "joined_at": self.members[(room, u)]["joined_at"].isoformat(),
                 "last_read_message_id": self.reads.get((room, u), 0)} for u in self._member_ids(room)]

    def rpc_messenger_create_group(self, body: dict[str, Any]) -> str:
        member = body["member"]
        self._staff(member)
        name = str(body.get("room_name") or "").strip()
        others = list(dict.fromkeys(i for i in body.get("members") or [] if i != member))
        if not 1 <= len(name) <= 40 or not others or not all(self.is_staff(i) for i in others):
            raise ValueError("invalid")
        room = str(uuid.uuid4())
        self.rooms[room] = {"id": room, "kind": "group", "name": name, "direct_key": None, "last_message_at": self.now()}
        for user in [*others, member]:
            self._join(room, user)
        return room

    def rpc_messenger_open_direct(self, body: dict[str, Any]) -> str:
        member, other = body["member"], body.get("other")
        self._staff(member)
        if not other or other == member or not self.is_staff(other):
            raise ValueError("invalid")
        key = f"{min(member, other)}:{max(member, other)}"
        room = next((r["id"] for r in self.rooms.values() if r["direct_key"] == key), None)
        if room is None:
            room = str(uuid.uuid4())
            self.rooms[room] = {"id": room, "kind": "direct", "name": None, "direct_key": key, "last_message_at": self.now()}
        for user in (member, other):
            row = self.members.get((room, user))
            if row is None or row["left_at"] is not None:
                # 역할 해제로 나갔던 쪽은 지금 시각부터 다시 참여
                self._join(room, user)
        return room

    def _group(self, room: str) -> None:
        if self.rooms.get(room, {}).get("kind") != "group":
            raise ValueError("invalid")

    def rpc_messenger_rename_room(self, body: dict[str, Any]) -> None:
        self._member(body["member"], body["room"])
        name = str(body.get("room_name") or "").strip()
        if not 1 <= len(name) <= 40:
            raise ValueError("invalid")
        self._group(body["room"])
        if self.rooms[body["room"]]["name"] != name:
            self.rooms[body["room"]]["name"] = name
            self._event(body["room"], "room")

    def rpc_messenger_add_members(self, body: dict[str, Any]) -> None:
        room = body["room"]
        self._member(body["member"], room)
        members = body.get("members") or []
        self._group(room)
        if not members or not all(self.is_staff(i) for i in members):
            raise ValueError("invalid")
        for user in dict.fromkeys(members):
            row = self.members.get((room, user))
            if row is None or row["left_at"] is not None:
                self._join(room, user)

    def rpc_messenger_leave_room(self, body: dict[str, Any]) -> None:
        room, member = body["room"], body["member"]
        self._member(member, room)
        self._group(room)
        self.members[(room, member)]["left_at"] = self.now()
        self._event(room, "room", actor=member)

    def rpc_messenger_set_setting(self, body: dict[str, Any]) -> None:
        self._member(body["member"], body["room"])
        row = self.settings.setdefault((body["room"], body["member"]), {"pinned": False, "muted": False})
        for column, key in (("pinned", "pin"), ("muted", "mute")):
            if body.get(key) is not None:
                row[column] = body[key]

    def rpc_messenger_get_messages(self, body: dict[str, Any]) -> list[dict[str, Any]]:
        member = body["member"]
        self._staff(member)
        result = []
        for message_id in sorted(set(body["ids"])):
            m = self.messages.get(message_id)
            joined = self._active(m["room_id"], member) if m else None
            if not m or not joined or m["created_at"] < joined["joined_at"]:
                continue
            reply = self.messages.get(m["reply_to_id"] or 0)
            reply_visible = bool(reply and reply["created_at"] >= joined["joined_at"])
            reply_body = ""
            if reply and reply_visible and reply["deleted_at"] is None:
                reply_file = self._attachment(reply["id"])
                reply_body = reply["body"][:120] or (f"📎 {reply_file['file_name']}" if reply_file else "")
            groups: dict[str, list[str]] = {}
            for r in sorted((r for r in self.reactions if r["message_id"] == m["id"]), key=lambda r: r["created_at"]):
                groups.setdefault(r["reaction"], []).append(r["user_id"])
            file = self._attachment(m["id"]) if m["deleted_at"] is None else None
            result.append({
                "message_id": m["id"], "room_id": m["room_id"], "sender_id": m["sender_id"],
                "client_message_id": m["client_message_id"],
                "body": m["body"] if m["deleted_at"] is None else "", "created_at": m["created_at"].isoformat(),
                "edited_at": m["edited_at"].isoformat() if m["edited_at"] else None, "deleted": m["deleted_at"] is not None,
                "reply_to_id": m["reply_to_id"], "reply_visible": reply_visible,
                "reply_sender_id": reply["sender_id"] if reply_visible else None,
                "reply_body": reply_body,
                "reply_deleted": bool(reply and reply["deleted_at"]),
                "reactions": [{"reaction": k, "user_ids": v} for k, v in groups.items()],
                "attachment": {k: file[k] for k in ("file_name", "content_type", "size_bytes", "kind")}
                | {"attachment_id": file["id"]} if file else None,
                "mention_ids": list(self.mentions.get(m["id"], [])),
                "pinned": m["id"] in self.pins,
            })
        return result

    def rpc_messenger_list_messages(self, body: dict[str, Any]) -> list[int]:
        joined = self._member(body["member"], body["room"])
        before = body.get("before")
        ids = sorted((m["id"] for m in self.messages.values() if m["room_id"] == body["room"]
                      and m["created_at"] >= joined and (before is None or m["id"] < before)), reverse=True)
        return ids[: min(max(body.get("page_size") or 50, 1), 100)]

    def rpc_messenger_send_message(self, body: dict[str, Any]) -> dict[str, Any]:
        member, room = body["member"], body["room"]
        joined = self._member(member, room)
        file = body.get("attachment")
        text = self._body(body.get("message_body"), allow_empty=file is not None)
        if not body.get("client_id"):
            raise ValueError("invalid")
        if file is not None and (
            not str(file.get("storage_path") or "").startswith(f"{room}/") or file.get("kind") not in ("image", "file")
            or file.get("content_type") not in CONTENT_TYPES or not 1 <= int(file.get("size_bytes") or 0) <= 3145728
            or not 1 <= len(str(file.get("file_name") or "")) <= 120
        ):
            raise ValueError("invalid")
        reply = body.get("reply_to")
        if reply is not None:
            target = self.messages.get(reply)
            if not target or target["room_id"] != room or target["created_at"] < joined:
                raise ValueError("invalid")
        for m in self.messages.values():
            if m["sender_id"] == member and m["client_message_id"] == body["client_id"]:
                return {"message_id": m["id"], "created": False}
        message_id = len(self.messages) + 1
        created = self.now()
        self.messages[message_id] = {"id": message_id, "room_id": room, "sender_id": member,
                                     "client_message_id": body["client_id"], "body": text, "reply_to_id": reply,
                                     "created_at": created, "edited_at": None, "deleted_at": None}
        self.rooms[room]["last_message_at"] = created
        if file is not None:
            attachment_id = str(uuid.uuid4())
            self.attachments[attachment_id] = {"id": attachment_id, "message_id": message_id, "room_id": room,
                                               **{k: file[k] for k in ("storage_path", "file_name", "content_type",
                                                                       "size_bytes", "kind")}}
        mentions = self._valid_mentions(member, room, body.get("mentions"))
        if mentions:
            self.mentions[message_id] = mentions
        self._event(room, "message", message_id, member)
        return {"message_id": message_id, "created": True}

    def rpc_messenger_edit_message(self, body: dict[str, Any]) -> None:
        m = self._visible(body["member"], body["message"])
        if m["sender_id"] != body["member"]:
            raise ValueError("forbidden")
        text = self._body(body.get("message_body"), allow_empty=self._attachment(m["id"]) is not None)
        if m["deleted_at"] is not None:
            raise ValueError("invalid")
        old = sorted(self.mentions.get(m["id"], []))
        new = self._valid_mentions(body["member"], m["room_id"], body.get("mentions"))
        self.mentions[m["id"]] = new
        if m["body"] != text or old != new:
            m["body"], m["edited_at"] = text, self.now()
            self._event(m["room_id"], "message", m["id"], m["sender_id"])

    def rpc_messenger_delete_message(self, body: dict[str, Any]) -> list[str]:
        m = self._visible(body["member"], body["message"])
        if m["sender_id"] != body["member"]:
            raise ValueError("forbidden")
        self.reactions = [r for r in self.reactions if r["message_id"] != m["id"]]
        if self.pins.pop(m["id"], None):
            self._event(m["room_id"], "room", actor=body["member"])
        self.mentions.pop(m["id"], None)
        file = self._attachment(m["id"])
        paths = []
        if file:
            paths.append(file["storage_path"])
            del self.attachments[file["id"]]
        if m["deleted_at"] is None:
            m["body"], m["deleted_at"] = "", self.now()
            self._event(m["room_id"], "message", m["id"], m["sender_id"])
        return paths

    def rpc_messenger_toggle_reaction(self, body: dict[str, Any]) -> bool:
        member = body["member"]
        m = self._visible(member, body["message"])
        if body.get("reaction_key") not in REACTIONS or m["deleted_at"] is not None:
            raise ValueError("invalid")
        mine = [r for r in self.reactions
                if r["message_id"] == m["id"] and r["user_id"] == member and r["reaction"] == body["reaction_key"]]
        self._event(m["room_id"], "message", m["id"], member)
        if mine:
            self.reactions.remove(mine[0])
            return False
        self.reactions.append({"message_id": m["id"], "user_id": member, "reaction": body["reaction_key"],
                               "created_at": self.now()})
        return True

    def rpc_messenger_set_pin(self, body: dict[str, Any]) -> None:
        member = body["member"]
        m = self._visible(member, body["message"])
        if not body.get("pin"):
            if self.pins.pop(m["id"], None):
                self._event(m["room_id"], "room", actor=member)
                self._event(m["room_id"], "message", m["id"], member)
            return
        if m["deleted_at"] is not None or sum(1 for p in self.pins.values() if p["room_id"] == m["room_id"]) >= MAX_PINS:
            raise ValueError("invalid")
        if m["id"] not in self.pins:
            self.pins[m["id"]] = {"message_id": m["id"], "room_id": m["room_id"], "pinned_by": member,
                                  "pinned_at": self.now()}
            self._event(m["room_id"], "room", actor=member)
            self._event(m["room_id"], "message", m["id"], member)

    def rpc_messenger_mark_read(self, body: dict[str, Any]) -> None:
        member, room = body["member"], body["room"]
        self._member(member, room)
        latest = max((m["id"] for m in self.messages.values() if m["room_id"] == room), default=0)
        target = min(body.get("message") or 0, latest)
        if target > self.reads.get((room, member), 0):
            self.reads[(room, member)] = target
            self._event(room, "read", target, member)

    def rpc_messenger_set_typing(self, body: dict[str, Any]) -> None:
        self._member(body["member"], body["room"])
        self.typing[(body["room"], body["member"])] = self.now() + timedelta(seconds=TYPING_SECONDS)

    def rpc_messenger_sync(self, body: dict[str, Any]) -> dict[str, Any]:
        member, after = body["member"], body.get("after")
        self._staff(member)
        limit = min(max(body.get("max_rows") or 200, 1), 500)
        now = self.now()
        settled = [e["id"] for e in self.events if e["created_at"] < now - timedelta(seconds=CURSOR_LAG_SECONDS)]
        hi = self.events[-1]["id"] if self.events else 0
        if after is None or after < 0:
            return {"cursor": max(settled, default=0), "reset": False, "has_more": False, "events": [], "typing": []}
        if after > hi:
            return {"cursor": hi, "reset": True, "has_more": False, "events": [], "typing": []}

        def seen(event: dict[str, Any]) -> bool:
            # 나간 방은 나간 순간의 이벤트까지만
            row = self.members.get((event["room_id"], member))
            return bool(row and (row["left_at"] is None or event["created_at"] <= row["left_at"]))

        picked = [e for e in self.events if e["id"] > after and seen(e)][:limit]
        bound = picked[-1]["id"] if len(picked) >= limit else hi
        cursor = max((i for i in settled if after < i <= bound), default=after)
        typing = [{"room_id": room, "user_id": user} for (room, user), expires in self.typing.items()
                  if expires > now and user != member and self._active(room, member)]
        return {
            "cursor": cursor, "reset": False, "has_more": len(picked) >= limit,
            "events": [{"event_id": e["id"], "room_id": e["room_id"], "kind": e["kind"], "message_id": e["message_id"],
                        "actor_id": e["actor_id"]} for e in picked],
            "typing": typing,
        }

    def rpc_messenger_search(self, body: dict[str, Any]) -> list[int]:
        member, room = body["member"], body.get("room")
        self._staff(member)
        needle = str(body.get("search_text") or "").strip()
        if not 1 <= len(needle) <= 100:
            raise ValueError("invalid")
        if room is not None:
            self._member(member, room)
        lowered = needle.lower()
        hits = []
        for m in self.messages.values():
            joined = self._active(m["room_id"], member)
            if not joined or m["created_at"] < joined["joined_at"] or m["deleted_at"] is not None:
                continue
            if room is not None and m["room_id"] != room:
                continue
            file = self._attachment(m["id"])
            if lowered in m["body"].lower() or (file and lowered in file["file_name"].lower()):
                hits.append(m["id"])
        return sorted(hits, reverse=True)[: min(max(body.get("max_rows") or 50, 1), 100)]

    def rpc_messenger_attachment(self, body: dict[str, Any]) -> list[dict[str, Any]]:
        member = body["member"]
        self._staff(member)
        file = self.attachments.get(str(body.get("attachment")))
        if not file:
            raise ValueError("not_found")
        self._visible(member, file["message_id"])
        return [{k: file[k] for k in ("storage_path", "file_name", "content_type", "size_bytes")}]
