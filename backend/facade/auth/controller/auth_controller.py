from fastapi import APIRouter, Cookie, Depends, Request, Response

from ...config.facade_config import ACCESS_COOKIE
from ...security.security_guard import owner_login, password_change_member, require_frontend
from ..model.auth_model import (
    Credentials,
    GoogleCallback,
    GoogleLoginStart,
    GuestSessionResult,
    MemberIdentity,
    OwnerAccessCallback,
    OwnerAccessResult,
    OwnerAccessStart,
    OwnerAccessStartResult,
    OwnerAccessStatus,
    OwnerTotpCode,
    OwnerTotpResult,
    OwnerTotpSetup,
    OwnerTotpSetupResult,
    PasswordChange,
    SessionResult,
    SignupResult,
)
from ..service.auth_service import GUEST_COOKIE, GUEST_SESSION_SECONDS, AuthService
from ..service.google_login_service import OAUTH_COOKIE, OAUTH_SESSION_SECONDS, GoogleLoginService
from ..service.owner_access_service import (
    OWNER_ACCESS_COOKIE,
    OWNER_ACCESS_SECONDS,
    OWNER_OAUTH_COOKIE,
    OWNER_OAUTH_SECONDS,
    OwnerAccessService,
)
from ..service.owner_totp_service import OWNER_TOTP_COOKIE, OWNER_TOTP_SETUP_SECONDS, OwnerTotpService

# Facade 인증 API. Router 는 요청 수신, Pydantic 입력 검증, Service 호출, 응답(쿠키 포함) 반환만 합니다.
# 경로·의존성은 backend/main.py 에 있던 것과 같습니다.

# 게스트로 시작하기: FacadeGateway 가 require_frontend 를 붙여 등록합니다.
router = APIRouter(prefix="/auth", tags=["auth"], include_in_schema=False)
# 로그인·회원가입·로그아웃·현재 사용자: 경로별 의존성을 여기서 겁니다(/me 는 기존처럼 Origin 검사 없음).
session_router = APIRouter(include_in_schema=False)


def is_https(request: Request) -> bool:
    # HTTPS(운영)에서는 인증 쿠키에 Secure 를 붙여 HTTP 로는 전송되지 않게 합니다. 로컬 HTTP 개발은 그대로 동작합니다.
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"


def set_session_cookie(request: Request, response: Response, session: dict):
    response.set_cookie(
        ACCESS_COOKIE, session["access_token"], httponly=True, samesite="lax", secure=is_https(request),
        max_age=session.get("expires_in", 3600),
    )


def request_ip(request: Request) -> str:
    return AuthService.client_ip(request.headers, request.client.host if request.client else "")


def clear_cookie(request: Request, response: Response, name: str):
    response.delete_cookie(name, httponly=True, samesite="lax", secure=is_https(request))


@router.post("/guest")
async def start_guest(request: Request, response: Response) -> GuestSessionResult:
    guest_token = await AuthService().start_guest(request.cookies.get(ACCESS_COOKIE))
    response.set_cookie(
        GUEST_COOKIE, guest_token, httponly=True, samesite="lax", secure=is_https(request),
        max_age=GUEST_SESSION_SECONDS,
    )
    # 활동 기록 미들웨어가 이 요청을 게스트 시작으로 기록할 수 있게 넘깁니다(응답에는 포함하지 않음).
    request.state.activity_guest_token = guest_token
    return GuestSessionResult(role="guest")


# 멤버십 Google 로그인: FacadeGateway 가 require_frontend 를 붙여 등록하므로 Origin 은 허용 목록의 값입니다.
@router.post("/google/start")
async def start_google_login(request: Request, response: Response) -> GoogleLoginStart:
    authorization_url, cookie = GoogleLoginService().start(request.headers["origin"])
    response.set_cookie(
        OAUTH_COOKIE, cookie, httponly=True, samesite="lax", secure=is_https(request), max_age=OAUTH_SESSION_SECONDS,
    )
    return GoogleLoginStart(authorization_url=authorization_url)


@router.post("/google/callback")
async def finish_google_login(data: GoogleCallback, request: Request, response: Response) -> SessionResult:
    session, member = await GoogleLoginService().finish(
        data, request.cookies.get(OAUTH_COOKIE), request.headers["origin"]
    )
    set_session_cookie(request, response, session)
    clear_cookie(request, response, OAUTH_COOKIE)
    clear_cookie(request, response, GUEST_COOKIE)
    request.state.activity_member_id = member.user_id
    return SessionResult(**AuthService.member_result(member))


# OWNER 추가 인증(Cloudflare Access): 기존 OWNER 로그인 위에 더합니다. OWNER 로 로그인한 요청만 받습니다.
@router.get("/owner-access")
async def owner_access_status(request: Request, member: MemberIdentity = Depends(owner_login)) -> OwnerAccessStatus:
    return OwnerAccessService().status(
        member, request.cookies[ACCESS_COOKIE], request.cookies.get(OWNER_ACCESS_COOKIE)
    )


@router.post("/owner-access/start")
async def start_owner_access(
    data: OwnerAccessStart, request: Request, response: Response, member: MemberIdentity = Depends(owner_login)
) -> OwnerAccessStartResult:
    authorization_url, cookie = OwnerAccessService().start(
        member, request.cookies[ACCESS_COOKIE], data.return_to, request.headers["origin"]
    )
    response.set_cookie(
        OWNER_OAUTH_COOKIE, cookie, httponly=True, samesite="lax", secure=is_https(request),
        max_age=OWNER_OAUTH_SECONDS,
    )
    return OwnerAccessStartResult(authorization_url=authorization_url)


@router.post("/owner-access/callback")
async def finish_owner_access(
    data: OwnerAccessCallback, request: Request, response: Response, member: MemberIdentity = Depends(owner_login)
) -> OwnerAccessResult:
    proof, result = await OwnerAccessService().finish(
        member, request.cookies[ACCESS_COOKIE], data, request.cookies.get(OWNER_OAUTH_COOKIE),
        request.headers["origin"],
    )
    response.set_cookie(
        OWNER_ACCESS_COOKIE, proof, httponly=True, samesite="lax", secure=is_https(request),
        max_age=OWNER_ACCESS_SECONDS,
    )
    clear_cookie(request, response, OWNER_OAUTH_COOKIE)
    return result


# OWNER 의 Google OTP(Supabase TOTP). 확인을 마치면 Supabase 가 새로 준 세션으로 로그인 쿠키를 바꿉니다.
@router.post("/owner-totp/verify")
async def verify_owner_totp(
    data: OwnerTotpCode, request: Request, response: Response, member: MemberIdentity = Depends(owner_login)
) -> OwnerAccessStatus:
    session = await OwnerTotpService().verify(member, request.cookies[ACCESS_COOKIE], data, request_ip(request))
    set_session_cookie(request, response, session)
    return OwnerAccessService().status(member, session["access_token"], None)


@router.post("/owner-totp/setup")
async def start_owner_totp_setup(
    data: OwnerTotpSetup, request: Request, response: Response, member: MemberIdentity = Depends(owner_login)
) -> OwnerTotpSetupResult:
    session, cookie, result = await OwnerTotpService().setup(
        member, request.cookies[ACCESS_COOKIE], data, request_ip(request)
    )
    if session:
        set_session_cookie(request, response, session)
    response.set_cookie(
        OWNER_TOTP_COOKIE, cookie, httponly=True, samesite="lax", secure=is_https(request),
        max_age=OWNER_TOTP_SETUP_SECONDS,
    )
    # OTP 비밀키가 브라우저나 중간 캐시에 남지 않게 합니다.
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/owner-totp/confirm")
async def confirm_owner_totp_setup(
    data: OwnerTotpCode, request: Request, response: Response, member: MemberIdentity = Depends(owner_login)
) -> OwnerTotpResult:
    session = await OwnerTotpService().confirm(
        member, request.cookies[ACCESS_COOKIE], data, request.cookies.get(OWNER_TOTP_COOKIE), request_ip(request)
    )
    set_session_cookie(request, response, session)
    clear_cookie(request, response, OWNER_TOTP_COOKIE)
    return OwnerTotpResult(totp_registered=True)


@session_router.post("/login", dependencies=[Depends(require_frontend)])
async def login(data: Credentials, request: Request, response: Response) -> SessionResult:
    service = AuthService()
    client_ip = service.client_ip(request.headers, request.client.host if request.client else "")
    session, member = await service.login(data, client_ip)
    set_session_cookie(request, response, session)
    # 게스트로 쓰다가 로그인하면 게스트 세션을 끝냅니다(방문자 식별자는 유지되어 방문자 수는 한 번만 집계).
    clear_cookie(request, response, GUEST_COOKIE)
    request.state.activity_member_id = member.user_id
    return SessionResult(**AuthService.member_result(member))


@session_router.post("/auth/password", dependencies=[Depends(require_frontend)])
async def change_password(
    data: PasswordChange,
    request: Request,
    response: Response,
    member: MemberIdentity = Depends(password_change_member),
) -> SessionResult:
    service = AuthService()
    client_ip = service.client_ip(request.headers, request.client.host if request.client else "")
    session, updated = await service.change_password(member, data, client_ip)
    set_session_cookie(request, response, session)
    # 새 세션이 발급되므로 이전 세션에 묶인 추가 인증(OWNER)은 끝냅니다.
    clear_cookie(request, response, OWNER_ACCESS_COOKIE)
    return SessionResult(**AuthService.member_result(updated))


@session_router.post("/signup", dependencies=[Depends(require_frontend)])
async def signup(data: Credentials) -> SignupResult:
    await AuthService().signup(data)
    return SignupResult(email=data.email, confirmed=False, is_admin=False)


@session_router.get("/me")
async def me(request: Request, naebiseo_access: str | None = Cookie(default=None)) -> SessionResult:
    return SessionResult(**await AuthService().read_me(naebiseo_access, request.cookies.get(GUEST_COOKIE)))


@session_router.post("/logout", dependencies=[Depends(require_frontend)])
async def logout(request: Request, response: Response, naebiseo_access: str | None = Cookie(default=None)):
    await AuthService().logout(naebiseo_access)
    clear_cookie(request, response, ACCESS_COOKIE)
    clear_cookie(request, response, GUEST_COOKIE)
    clear_cookie(request, response, OWNER_ACCESS_COOKIE)
    clear_cookie(request, response, OWNER_TOTP_COOKIE)
    return {"ok": True}
