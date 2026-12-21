from fastapi import APIRouter, Request, Response

from ..model.auth_model import GuestSessionResult
from ..service.auth_service import ACCESS_COOKIE, GUEST_COOKIE, GUEST_SESSION_SECONDS, AuthService

# Router 는 요청 수신, Pydantic 입력 검증, Service 호출, 응답(쿠키 포함) 반환만 합니다.
router = APIRouter(prefix="/auth", tags=["auth"], include_in_schema=False)


@router.post("/guest")
async def start_guest(request: Request, response: Response) -> GuestSessionResult:
    guest_token = await AuthService().start_guest(request.cookies.get(ACCESS_COOKIE))
    response.set_cookie(
        GUEST_COOKIE, guest_token, httponly=True, samesite="lax", max_age=GUEST_SESSION_SECONDS
    )
    # 활동 기록 미들웨어가 이 요청을 게스트 시작으로 기록할 수 있게 넘깁니다(응답에는 포함하지 않음).
    request.state.activity_guest_token = guest_token
    return GuestSessionResult(role="guest")
