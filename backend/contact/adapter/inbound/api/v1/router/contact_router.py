from fastapi import APIRouter, Request

from ......use_cases.dtos.contact_dto import ContactRequest, ContactResult
from ......use_cases.interactors.contact_interactor import ContactInteractor
from .....outbound.external.resend_mail_sender import ResendMailSender
from .....outbound.repository.supabase_contact_repository import SupabaseContactRepository

# Router 는 요청 수신, Pydantic 입력 검증, Interactor 호출, 응답 반환만 합니다.
router = APIRouter(prefix="/contact", tags=["contact"])


@router.post("", include_in_schema=False)
def send_contact_mail(data: ContactRequest, request: Request) -> ContactResult:
    return ContactInteractor(SupabaseContactRepository(), ResendMailSender()).send(data, request.headers, request.client.host if request.client else "")
