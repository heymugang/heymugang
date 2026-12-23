from uuid import UUID

from fastapi import APIRouter, Query

from ......use_cases.dtos.contact_dto import MailboxAttachmentFile, MailboxList, MailboxMessage, MailboxReadRequest, MailboxReadResult, MailboxUnreadCount
from ......domain.constants.contact_constants import MAX_SEARCH_LENGTH
from ......use_cases.interactors.mailbox_interactor import MailboxInteractor
from .....outbound.repository.supabase_contact_repository import SupabaseContactRepository

# CEO 만수 우편함(관리자 전용). 관리자 권한 검증은 Hub 등록 시(backend/hub/spoke_registry.py, 접근 등급 admin) Facade 의 require_admin 의존성으로 겁니다.
# Router 는 요청 수신, Pydantic 입력 검증, Interactor 호출, 응답 반환만 합니다.
router = APIRouter(prefix="/admin/mailbox", tags=["mailbox"], include_in_schema=False)


@router.get("")
def list_messages(query: str | None = Query(default=None, max_length=MAX_SEARCH_LENGTH)) -> MailboxList:
    return MailboxInteractor(SupabaseContactRepository()).list_messages(query)


@router.get("/unread-count")
def unread_count() -> MailboxUnreadCount:
    return MailboxInteractor(SupabaseContactRepository()).unread_count()


@router.get("/{message_id}")
def get_message(message_id: UUID) -> MailboxMessage:
    return MailboxInteractor(SupabaseContactRepository()).get_message(str(message_id))


@router.post("/{message_id}/read")
def set_read(message_id: UUID, data: MailboxReadRequest) -> MailboxReadResult:
    return MailboxInteractor(SupabaseContactRepository()).set_read(str(message_id), data.is_read)


@router.get("/{message_id}/attachments/{attachment_id}")
def get_attachment(message_id: UUID, attachment_id: UUID) -> MailboxAttachmentFile:
    return MailboxInteractor(SupabaseContactRepository()).get_attachment(str(message_id), str(attachment_id))
