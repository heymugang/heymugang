from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ...domain.constants.messenger_constants import (
    MAX_ATTACHMENT_BASE64,
    MAX_BODY_LENGTH,
    MAX_GROUP_INVITES,
    MAX_MENTIONS,
    MAX_ROOM_NAME_LENGTH,
    AttachmentKind,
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


class MessengerPin(BaseModel):
    """공지·중요 메시지 고정(가장 최근 것이 방 위쪽 공지로 보임)"""

    message_id: int
    sender_name: str
    preview: str
    pinned_by_name: str
    pinned_at: datetime


class MessengerRoom(BaseModel):
    room_id: str
    kind: RoomKind
    name: str
    member_keys: list[str]
    pinned: bool
    muted: bool
    unread_count: int
    # 읽지 않은 메시지 중 나를 @멘션한 수(알림을 끈 방도 배지에 더함)
    mention_count: int
    last_message: MessengerLastMessage | None
    last_message_at: datetime
    joined_at: datetime
    pins: list[MessengerPin]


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


class MessengerAttachment(BaseModel):
    attachment_id: str
    file_name: str
    content_type: str
    size_bytes: int
    kind: AttachmentKind


class MessengerMention(BaseModel):
    member_key: str
    display_name: str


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
    attachment: MessengerAttachment | None
    mentions: list[MessengerMention]
    mentions_me: bool
    pinned: bool


class MessengerMessagePage(BaseModel):
    messages: list[MessengerMessage]
    has_more: bool


class MessengerSearchResult(BaseModel):
    query: str
    messages: list[MessengerMessage]


class MessengerAttachmentFile(BaseModel):
    """첨부파일 내용(우편함 첨부와 같은 방식: base64)"""

    file_name: str
    content_type: str
    size_bytes: int
    content_base64: str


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
class AttachmentUpload(_Request):
    file_name: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1, max_length=MAX_ATTACHMENT_BASE64)


class SendMessageRequest(_Request):
    client_message_id: UUID
    # 첨부만 보낼 때는 비워 둘 수 있습니다(본문·첨부 중 하나는 있어야 함).
    body: str = Field(default="", max_length=MAX_BODY_LENGTH)
    reply_to_id: int | None = Field(default=None, ge=1)
    mention_keys: list[str] = Field(default_factory=list, max_length=MAX_MENTIONS)
    attachment: AttachmentUpload | None = None

    @model_validator(mode="after")
    def _needs_content(self) -> "SendMessageRequest":
        if not self.body and self.attachment is None:
            raise ValueError("메시지 내용이나 첨부파일이 필요합니다.")
        return self


class EditMessageRequest(_Request):
    body: str = Field(default="", max_length=MAX_BODY_LENGTH)
    mention_keys: list[str] = Field(default_factory=list, max_length=MAX_MENTIONS)


class PinRequest(_Request):
    pinned: bool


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
