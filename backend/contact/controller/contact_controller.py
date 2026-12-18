from fastapi import APIRouter, Request

from ..model.contact_model import ContactRequest, ContactResult
from ..service.contact_service import ContactService

# Router 는 요청 수신, Pydantic 입력 검증, Service 호출, 응답 반환만 합니다.
router = APIRouter(prefix="/contact", tags=["contact"])


@router.post("", include_in_schema=False)
def send_contact_mail(data: ContactRequest, request: Request) -> ContactResult:
    return ContactService().send(data, request.headers, request.client.host if request.client else "")
