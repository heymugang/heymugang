from fastapi import Cookie, Depends, HTTPException, Request

from ..auth.model.auth_model import MemberIdentity
from ..auth.service.auth_service import GUEST_COOKIE, ROLE_OWNER, STAFF_ROLES, AuthService
from ..auth.service.owner_access_service import OWNER_ACCESS_COOKIE, OwnerAccessService
from ..config.facade_config import ACCESS_COOKIE, FRONTEND_ORIGINS, PUBLIC_BACKEND_URL, SWAGGER_GET_PATHS

# Facade 보안 의존성: 모든 요청의 입구에서 Origin·로그인·관리자·게스트를 검사합니다.
# Hub 는 이 함수를 직접 import 하지 않고, Facade(FacadeGateway)가 접근 등급별로 넘겨줍니다.
# 권한은 프론트엔드가 보낸 값을 믿지 않고, Supabase 가 검증한 토큰의 사용자 UUID 로 member_profiles 를 매 요청 조회해 정합니다.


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


def require_changed_password(member: MemberIdentity) -> None:
    if member.must_change_password:
        raise HTTPException(403, "임시 비밀번호를 새 비밀번호로 바꾼 뒤 이용해 주세요.")


async def authenticated_member(naebiseo_access: str | None = Cookie(default=None)) -> MemberIdentity:
    """비밀번호 변경·추가 인증 API 전용: 임시 비밀번호 상태의 회원도 통과합니다. 그 밖의 회원 API 는 current_user 를 씁니다."""
    return await AuthService().authenticate(naebiseo_access)


def require_owner_access(request: Request, member: MemberIdentity) -> None:
    """OWNER 의 Cloudflare 추가 인증. 기능이 꺼져 있거나 OWNER 가 아니면 아무것도 요구하지 않습니다."""
    OwnerAccessService().require(
        member, request.cookies.get(ACCESS_COOKIE), request.cookies.get(OWNER_ACCESS_COOKIE)
    )


async def password_change_member(
    request: Request, member: MemberIdentity = Depends(authenticated_member)
) -> MemberIdentity:
    """비밀번호 변경: 회원 본인. OWNER 는 추가 인증도 마쳐야 합니다."""
    require_owner_access(request, member)
    return member


async def owner_login(member: MemberIdentity = Depends(authenticated_member)) -> MemberIdentity:
    """추가 인증 API 전용: OWNER 로 로그인했는지만 봅니다. 비밀번호 변경에도 추가 인증이 필요해 임시 비밀번호 상태도 통과합니다."""
    if member.role != ROLE_OWNER:
        raise HTTPException(403, "최고관리자 권한이 필요합니다.")
    return member


async def current_user(request: Request, member: MemberIdentity = Depends(authenticated_member)) -> MemberIdentity:
    """지정 회원만 통과: 토큰 서명·만료 검증 + UUID 로 member_profiles 조회(허용 목록·역할). 게스트 쿠키로는 통과할 수 없습니다."""
    require_changed_password(member)
    # Spoke 가 요청한 회원을 알 수 있게 넘깁니다(프론트엔드가 보낸 값이 아니라 서버가 확인한 값).
    request.state.member = member
    return member


async def require_admin(request: Request, member: MemberIdentity = Depends(current_user)) -> MemberIdentity:
    """관리자 페이지 등급: OWNER·ADMIN."""
    if member.role not in STAFF_ROLES:
        raise HTTPException(403, "관리자 권한이 필요합니다.")
    # 관리자 Spoke(backend/spokes/admin)가 응답의 email 필드에 쓰도록 넘깁니다.
    request.state.admin_email = member.email
    return member


async def require_owner(request: Request, member: MemberIdentity = Depends(current_user)) -> MemberIdentity:
    """최고관리자 등급: 회원 관리, 접속 및 활동 이력, 우편함, 사주 요청 관리."""
    if member.role != ROLE_OWNER:
        raise HTTPException(403, "최고관리자 권한이 필요합니다.")
    require_owner_access(request, member)
    request.state.admin_email = member.email
    return member


# 채팅: 회원 또는 게스트(서명·유효 시간 검증)만 사용할 수 있습니다. 관리자 API 는 require_admin·require_owner 로만 엽니다.
async def current_member_or_guest(
    request: Request, naebiseo_access: str | None = Cookie(default=None)
):
    if naebiseo_access:
        try:
            member = await AuthService().authenticate(naebiseo_access)
        except HTTPException as error:
            # 만료·차단된 회원 세션은 게스트 쿠키가 있을 때만 게스트로 이어 씁니다. 그 밖의 오류(권한 확인 불가 등)는 거부합니다.
            if error.status_code != 401:
                raise
        else:
            require_changed_password(member)
            request.state.member = member
            return {"role": "member", "member": member}
    if AuthService().verify_guest_token(request.cookies.get(GUEST_COOKIE)):
        return {"role": "guest"}
    raise HTTPException(401, "로그인하거나 게스트로 시작해 주세요.")
