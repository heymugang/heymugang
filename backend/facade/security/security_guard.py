from fastapi import Cookie, Depends, HTTPException, Request

from ..auth.repository.auth_repository import AuthRepository
from ..auth.service.auth_service import GUEST_COOKIE, AuthService
from ..config.facade_config import FRONTEND_ORIGINS, PUBLIC_BACKEND_URL, SWAGGER_GET_PATHS

# Facade 보안 의존성: 모든 요청의 입구에서 Origin·로그인·관리자·게스트를 검사합니다.
# Hub 는 이 함수를 직접 import 하지 않고, Facade(FacadeGateway)가 접근 등급별로 넘겨줍니다.
# backend/main.py 에 있던 함수를 그대로 옮겼습니다(이름·응답 코드·메시지 변경 없음).


def require_frontend(request: Request):
    if (
        request.method == "GET"
        and request.url.path in SWAGGER_GET_PATHS
        and request.headers.get("sec-fetch-site") == "same-origin"
    ):
        # Behind a proxy, use the configured public URL for the exact Referer check.
        docs_path = request.app.url_path_for("swagger_ui_html")
        docs_url = (
            f"{PUBLIC_BACKEND_URL}{docs_path}"
            if PUBLIC_BACKEND_URL
            else str(request.url_for("swagger_ui_html"))
        )
        if request.headers.get("referer") == docs_url:
            return
    if request.headers.get("origin") not in FRONTEND_ORIGINS:
        raise HTTPException(403, "허용되지 않은 요청입니다.")


async def current_user(naebiseo_access: str | None = Cookie(default=None)):
    if not naebiseo_access:
        raise HTTPException(401, "로그인해 주세요.")
    result = await AuthRepository().auth_api("GET", "user", token=naebiseo_access)
    if not result.is_success:
        raise HTTPException(401, "다시 로그인해 주세요.")
    return result.json()


async def require_admin(request: Request, user=Depends(current_user)):
    if not AuthService.is_admin_user(user):
        raise HTTPException(403, "관리자 권한이 필요합니다.")
    # 관리자 Spoke(backend/spokes/admin)가 응답의 email 필드에 쓰도록 넘깁니다.
    request.state.admin_email = user.get("email") or ""
    return user


# 채팅: 회원 또는 게스트(서명·유효 시간 검증)만 사용할 수 있습니다. 관리자 API 는 계속 require_admin 으로만 엽니다.
async def current_member_or_guest(
    request: Request, naebiseo_access: str | None = Cookie(default=None)
):
    if naebiseo_access:
        result = await AuthRepository().auth_api("GET", "user", token=naebiseo_access)
        if result.is_success:
            return {"role": "member", "user": result.json()}
    if AuthService().verify_guest_token(request.cookies.get(GUEST_COOKIE)):
        return {"role": "guest"}
    raise HTTPException(401, "로그인하거나 게스트로 시작해 주세요.")
