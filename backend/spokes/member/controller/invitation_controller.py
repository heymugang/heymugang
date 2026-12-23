from fastapi import APIRouter, Response

from ..model.member_model import (
    InvitationComplete,
    InvitationCompleteResult,
    InvitationInfo,
    InvitationTokenRequest,
)
from ..service.invitation_service import InvitationService

# 초대 메일 링크로 최초 비밀번호 설정(로그인 전 회원). Hub 에 접근 등급 public(허용 Origin 검사)으로 등록합니다.
# 토큰은 주소(URL)가 아니라 POST 본문으로만 받아 서버·프록시 접근 로그에 남지 않게 합니다.
# Router 는 요청 수신, Pydantic 입력 검증, Service 호출, 응답 반환만 합니다.
router = APIRouter(prefix="/member-invitations", tags=["member"], include_in_schema=False)


@router.post("/verify")
async def verify_invitation(data: InvitationTokenRequest, response: Response) -> InvitationInfo:
    response.headers["Cache-Control"] = "no-store"
    return await InvitationService().verify(data.token)


@router.post("/complete")
async def complete_invitation(data: InvitationComplete, response: Response) -> InvitationCompleteResult:
    response.headers["Cache-Control"] = "no-store"
    return await InvitationService().complete(data)
