from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from ...domain.constants.messenger_constants import (
    MAX_BODY_LENGTH,
    MAX_GROUP_INVITES,
    MAX_ROOM_NAME_LENGTH,
    Reaction,
    RoomKind,
)

# 메신저 API 요청·응답 계약. 회원은 UUID 대신 서버가 만든 불투명 키(member_key)로만 주고받습니다.
# TypeScript 타입: frontend/lib/messenger-types.ts


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# 응답
class MessengerMember(BaseModel):
    member_key: str
    display_name: str
    character_key: str | None
    role: str
    online: bool


class MessengerLastMessage(BaseModel):
    message_id: int
    sender_key: str | None
    sender_name: str
    preview: str
    deleted: bool


class MessengerRoom(BaseModel):
    room_id: str
    kind: RoomKind
    name: str
    member_keys: list[str]
    pinned: bool
    muted: bool
    unread_count: int
    last_message: MessengerLastMessage | None
    last_message_at: datetime
    joined_at: datetime


class MessengerReply(BaseModel):
    message_id: int
    visible: bool
    sender_name: str
    preview: str
    deleted: bool


class MessengerReactionSummary(BaseModel):
    reaction: Reaction
    count: int
    member_keys: list[str]
    member_names: list[str]
    reacted_by_me: bool


class MessengerMessage(BaseModel):
    message_id: int
    room_id: str
    client_message_id: str
    sender_key: str | None
    sender_name: str
    sender_character_key: str | None
    mine: bool
    body: str
    created_at: datetime
    edited_at: datetime | None
    deleted: bool
    reply_to: MessengerReply | None
    reactions: list[MessengerReactionSummary]


class MessengerMessagePage(BaseModel):
    messages: list[MessengerMessage]
    has_more: bool


class MessengerReadState(BaseModel):
    room_id: str
    member_key: str
    last_read_message_id: int


class MessengerTyping(BaseModel):
    room_id: str
    member_key: str


class MessengerPolling(BaseModel):
    open_seconds: int
    idle_seconds: int
    members_refresh_seconds: int


class MessengerBootstrap(BaseModel):
    me: str
    members: list[MessengerMember]
    rooms: list[MessengerRoom]
    unread_total: int
    cursor: int
    polling: MessengerPolling


class MessengerSync(BaseModel):
    cursor: int
    reset: bool
    has_more: bool
    messages: list[MessengerMessage]
    reads: list[MessengerReadState]
    # 바뀐 방만(전체 목록이 아님). removed_room_ids 는 내가 더 이상 참여하지 않는 방
    rooms: list[MessengerRoom]
    removed_room_ids: list[str]
    typing: list[MessengerTyping]
    # 방 목록이 바뀌었을 때만 값이 있습니다(없으면 화면의 기존 값 유지).
    unread_total: int | None
    # presence=true 로 요청했을 때만 값이 있습니다.
    members: list[MessengerMember] | None


class MessengerAck(BaseModel):
    ok: bool


# 요청
class SendMessageRequest(_Request):
    client_message_id: UUID
    body: str = Field(min_length=1, max_length=MAX_BODY_LENGTH)
    reply_to_id: int | None = Field(default=None, ge=1)


class EditMessageRequest(_Request):
    body: str = Field(min_length=1, max_length=MAX_BODY_LENGTH)


class ReactionRequest(_Request):
    reaction: Reaction


class MarkReadRequest(_Request):
    message_id: int = Field(ge=1)


class CreateGroupRequest(_Request):
    name: str = Field(min_length=1, max_length=MAX_ROOM_NAME_LENGTH)
    member_keys: list[str] = Field(min_length=1, max_length=MAX_GROUP_INVITES)


class OpenDirectRequest(_Request):
    member_key: str = Field(min_length=1, max_length=64)


class RenameRoomRequest(_Request):
    name: str = Field(min_length=1, max_length=MAX_ROOM_NAME_LENGTH)


class InviteMembersRequest(_Request):
    member_keys: list[str] = Field(min_length=1, max_length=MAX_GROUP_INVITES)


class RoomSettingsRequest(_Request):
    pinned: bool | None = None
    muted: bool | None = None
