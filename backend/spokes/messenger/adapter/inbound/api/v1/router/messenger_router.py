from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, Response

from ......adapter.outbound.orm.messenger_orm import MessengerOrm
from ......domain.constants.messenger_constants import MAX_SEARCH_LENGTH, PAGE_SIZE
from ......use_cases.interactors.messenger_interactor import MessengerInteractor
from ..schema.messenger_schema import (
    CreateGroupRequest,
    EditMessageRequest,
    InviteMembersRequest,
    MarkReadRequest,
    MessengerAck,
    MessengerAttachmentFile,
    MessengerBootstrap,
    MessengerMessage,
    MessengerMessagePage,
    MessengerReadState,
    MessengerRoom,
    MessengerSearchResult,
    MessengerSync,
    OpenDirectRequest,
    PinRequest,
    ReactionRequest,
    RenameRoomRequest,
    RoomSettingsRequest,
    SendMessageRequest,
)

# HEYMUGANG TEAM 메신저. Hub 에 접근 등급 admin(OWNER·ADMIN, 임시 비밀번호 상태 제외)으로 등록합니다.
# 요청자는 Facade 가 인증해 request.state.member 로 넘긴 회원이며, 프론트엔드가 보낸 사용자 값은 받지 않습니다.
# Router 는 요청 수신, Pydantic 입력 검증, 유스케이스 호출, 응답 반환만 합니다.
router = APIRouter(prefix="/messenger", tags=["messenger"], include_in_schema=False)

RoomId = Path(description="대화방 ID")
MessageId = Path(ge=1, le=2**62, description="메시지 ID")


def _interactor() -> MessengerInteractor:
    return MessengerInteractor(repository=MessengerOrm())


def _member(request: Request) -> str:
    return str(request.state.member.user_id)


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.get("/bootstrap")
async def bootstrap(request: Request, response: Response) -> MessengerBootstrap:
    _no_store(response)
    return await _interactor().bootstrap(_member(request))


@router.get("/sync")
async def sync(
    request: Request,
    response: Response,
    cursor: int = Query(ge=0, le=2**62),
    presence: bool = Query(default=False),
) -> MessengerSync:
    _no_store(response)
    return await _interactor().sync(_member(request), cursor, presence)


@router.post("/rooms/group")
async def create_group(data: CreateGroupRequest, request: Request) -> MessengerRoom:
    return await _interactor().create_group(_member(request), data)


@router.post("/rooms/direct")
async def open_direct(data: OpenDirectRequest, request: Request) -> MessengerRoom:
    return await _interactor().open_direct(_member(request), data.member_key)


@router.get("/rooms/{room_id}/messages")
async def list_messages(
    request: Request,
    response: Response,
    room_id: UUID = RoomId,
    before: int | None = Query(default=None, ge=1, le=2**62),
    limit: int = Query(default=PAGE_SIZE, ge=1, le=99),
) -> MessengerMessagePage:
    _no_store(response)
    return await _interactor().list_messages(_member(request), str(room_id), before, limit)


@router.post("/rooms/{room_id}/messages")
async def send_message(data: SendMessageRequest, request: Request, room_id: UUID = RoomId) -> MessengerMessage:
    return await _interactor().send_message(_member(request), str(room_id), data)


@router.get("/rooms/{room_id}/reads")
async def read_states(request: Request, response: Response, room_id: UUID = RoomId) -> list[MessengerReadState]:
    _no_store(response)
    return await _interactor().read_states(_member(request), str(room_id))


@router.post("/rooms/{room_id}/read")
async def mark_read(data: MarkReadRequest, request: Request, room_id: UUID = RoomId) -> MessengerAck:
    return await _interactor().mark_read(_member(request), str(room_id), data.message_id)


@router.post("/rooms/{room_id}/typing")
async def set_typing(request: Request, room_id: UUID = RoomId) -> MessengerAck:
    return await _interactor().set_typing(_member(request), str(room_id))


@router.post("/rooms/{room_id}/rename")
async def rename_room(data: RenameRoomRequest, request: Request, room_id: UUID = RoomId) -> MessengerRoom:
    return await _interactor().rename_room(_member(request), str(room_id), data.name)


@router.post("/rooms/{room_id}/invite")
async def invite_members(data: InviteMembersRequest, request: Request, room_id: UUID = RoomId) -> MessengerRoom:
    return await _interactor().invite_members(_member(request), str(room_id), data)


@router.post("/rooms/{room_id}/leave")
async def leave_room(request: Request, room_id: UUID = RoomId) -> MessengerAck:
    return await _interactor().leave_room(_member(request), str(room_id))


@router.post("/rooms/{room_id}/settings")
async def update_settings(data: RoomSettingsRequest, request: Request, room_id: UUID = RoomId) -> MessengerRoom:
    return await _interactor().update_settings(_member(request), str(room_id), data)


@router.post("/messages/{message_id}/edit")
async def edit_message(data: EditMessageRequest, request: Request, message_id: int = MessageId) -> MessengerMessage:
    return await _interactor().edit_message(_member(request), message_id, data)


@router.post("/messages/{message_id}/delete")
async def delete_message(request: Request, message_id: int = MessageId) -> MessengerMessage:
    return await _interactor().delete_message(_member(request), message_id)


@router.post("/messages/{message_id}/reactions")
async def toggle_reaction(data: ReactionRequest, request: Request, message_id: int = MessageId) -> MessengerMessage:
    return await _interactor().toggle_reaction(_member(request), message_id, data.reaction)


@router.post("/messages/{message_id}/pin")
async def set_pin(data: PinRequest, request: Request, message_id: int = MessageId) -> MessengerMessage:
    return await _interactor().set_pin(_member(request), message_id, data.pinned)


@router.get("/search")
async def search(
    request: Request,
    response: Response,
    q: str = Query(min_length=1, max_length=MAX_SEARCH_LENGTH),
    room_id: UUID | None = Query(default=None),
) -> MessengerSearchResult:
    _no_store(response)
    return await _interactor().search(_member(request), q, str(room_id) if room_id else None)


@router.get("/attachments/{attachment_id}")
async def download_attachment(request: Request, response: Response, attachment_id: UUID) -> MessengerAttachmentFile:
    _no_store(response)
    return await _interactor().download_attachment(_member(request), str(attachment_id))
