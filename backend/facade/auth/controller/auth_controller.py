from fastapi import APIRouter, Cookie, Depends, Request, Response

from ...config.facade_config import ACCESS_COOKIE
from ...security.security_guard import require_frontend
from ..model.auth_model import Credentials, GuestSessionResult
from ..service.auth_service import GUEST_COOKIE, GUEST_SESSION_SECONDS, AuthService

# Facade 인증 API. Router 는 요청 수신, Pydantic 입력 검증, Service 호출, 응답(쿠키 포함) 반환만 합니다.
# 경로·의존성·응답은 backend/main.py 에 있던 것과 같습니다.

# 게스트로 시작하기: FacadeGateway 가 require_frontend 를 붙여 등록합니다.
router = APIRouter(prefix="/auth", tags=["auth"], include_in_schema=False)
# 로그인·회원가입·로그아웃·현재 사용자: 경로별 의존성을 여기서 겁니다(/me 는 기존처럼 Origin 검사 없음).
session_router = APIRouter(include_in_schema=False)


def set_session_cookie(response: Response, session: dict):
    response.set_cookie(
        ACCESS_COOKIE, session["access_token"], httponly=True, samesite="lax",
        max_age=session.get("expires_in", 3600),
    )


@router.post("/guest")
async def start_guest(request: Request, response: Response) -> GuestSessionResult:
    guest_token = await AuthService().start_guest(request.cookies.get(ACCESS_COOKIE))
    response.set_cookie(
        GUEST_COOKIE, guest_token, httponly=True, samesite="lax", max_age=GUEST_SESSION_SECONDS
    )
    # 활동 기록 미들웨어가 이 요청을 게스트 시작으로 기록할 수 있게 넘깁니다(응답에는 포함하지 않음).
    request.state.activity_guest_token = guest_token
    return GuestSessionResult(role="guest")


@session_router.post("/login", dependencies=[Depends(require_frontend)])
async def login(data: Credentials, request: Request, response: Response):
    session = await AuthService().login(data)
    set_session_cookie(response, session)
    # 게스트로 쓰다가 로그인하면 게스트 세션을 끝냅니다(방문자 식별자는 유지되어 방문자 수는 한 번만 집계).
    response.delete_cookie(GUEST_COOKIE, httponly=True, samesite="lax")
    user = session["user"]
    request.state.activity_member_id = user.get("id")
    return AuthService.member_result(user, user["email"])


@session_router.post("/signup", dependencies=[Depends(require_frontend)])
async def signup(data: Credentials, request: Request, response: Response):
    payload = await AuthService().signup(data)
    if payload.get("access_token"):
        set_session_cookie(response, payload)
        response.delete_cookie(GUEST_COOKIE, httponly=True, samesite="lax")
        user = payload.get("user") or {}
        request.state.activity_member_id = user.get("id")
        result = AuthService.member_result(user, user.get("email", data.email))
        return {"email": result["email"], "confirmed": True, "is_admin": result["is_admin"], "role": result["role"]}
    return {"email": data.email, "confirmed": False, "is_admin": False}


@session_router.get("/me")
async def me(request: Request, naebiseo_access: str | None = Cookie(default=None)):
    return await AuthService().read_me(naebiseo_access, request.cookies.get(GUEST_COOKIE))


@session_router.post("/logout", dependencies=[Depends(require_frontend)])
async def logout(response: Response, naebiseo_access: str | None = Cookie(default=None)):
    await AuthService().logout(naebiseo_access)
    response.delete_cookie(ACCESS_COOKIE, httponly=True, samesite="lax")
    response.delete_cookie(GUEST_COOKIE, httponly=True, samesite="lax")
    return {"ok": True}
