import base64
import hashlib
import hmac
import logging
import secrets
import time
from urllib.parse import urlencode

from fastapi import HTTPException

from ..model.auth_model import GoogleCallback, MemberIdentity
from ..repository.google_repository import GoogleRepository
from .auth_service import AuthService

logger = logging.getLogger("uvicorn.error")

OAUTH_COOKIE = "naebiseo_oauth"
OAUTH_SESSION_SECONDS = 10 * 60
AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_ISSUERS = {"https://accounts.google.com", "accounts.google.com"}
# Google Cloud 의 '승인된 리디렉션 URI' 에 프론트엔드 주소마다 이 경로를 붙여 등록합니다.
CALLBACK_PATH = "/auth/callback"
CLOCK_SKEW_SECONDS = 60
LOGIN_FAILED_MESSAGE = "Google 로그인에 실패했습니다. 다시 시도해 주세요."
# 등록되지 않은 계정과 로그인이 차단된 계정은 같은 문구로 답합니다.
NOT_MEMBER_MESSAGE = "멤버십 승인을 받은 Google 계정만 로그인할 수 있습니다."
# 멤버십(Google)과 관리자 인증은 분리합니다. 관리자 계정은 기존 이메일 로그인만 사용합니다.
MEMBERSHIP_ROLES = {"user"}


class GoogleLoginRejected(HTTPException):
    """reason: 서버 로그에만 남기는 고정된 사유 코드. 이메일·회원 ID·토큰 등 요청에서 온 값은 넣지 않습니다."""

    def __init__(self, status_code: int, detail: str, reason: str):
        super().__init__(status_code, detail)
        self.reason = reason


class GoogleLoginService:
    """Use case: 멤버십 Google 로그인(Authorization Code + PKCE).

    순서: Google 토큰 확인 → 이메일 인증 여부 → 사전 등록·활성 회원 확인 → 그 뒤에만 Supabase 세션(JWT) 발급.
    - 회원이 아니면 Supabase 를 부르지 않으므로 계정이 자동으로 만들어지지 않습니다.
    - 역할은 Google 정보가 아니라 이메일 로그인과 같은 resolve_member(member_profiles)로만 정합니다.
    - ID 토큰은 Google 에서 TLS 로 직접 받아 클레임을 확인하고, 서명은 Supabase 가 세션 발급 전에 Google 공개키로 확인합니다.
    """

    def __init__(self, auth: AuthService | None = None, google: GoogleRepository | None = None):
        self.auth = auth or AuthService()
        self.google = google or GoogleRepository()

    # ---------- 시작 ----------

    def start(self, origin: str) -> tuple[str, str]:
        """(Google 로그인 주소, 브라우저 확인용 HttpOnly 쿠키 값)을 돌려줍니다. origin 은 require_frontend 가 허용한 값입니다."""
        client_id, _ = self.google.client()
        state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        query = urlencode({
            "client_id": client_id,
            "redirect_uri": f"{origin}{CALLBACK_PATH}",
            "response_type": "code",
            "scope": "openid email",
            "state": state,
            "nonce": self._hash_nonce(nonce),
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "prompt": "select_account",
        })
        value = f"{state}.{nonce}.{verifier}.{int(time.time())}"
        return f"{AUTHORIZE_URL}?{query}", f"{value}.{self._sign(value)}"

    @staticmethod
    def _hash_nonce(nonce: str) -> str:
        # Google 에는 해시를, Supabase 에는 원문을 보냅니다. Supabase 가 해시해서 토큰의 nonce 와 비교합니다.
        return hashlib.sha256(nonce.encode()).hexdigest()

    def _sign(self, value: str) -> str:
        return self.auth._sign(f"oauth:{value}")

    def _read_cookie(self, cookie: str | None, state: str) -> tuple[str, str]:
        """로그인을 시작한 브라우저인지 확인하고 (nonce, code_verifier)를 돌려줍니다."""
        reason = "cookie_invalid" if cookie else "cookie_missing"
        parts = (cookie or "").split(".")
        if len(parts) == 5 and cookie and cookie.isascii() and state.isascii():
            saved_state, nonce, verifier, issued_at, signature = parts
            if hmac.compare_digest(signature, self._sign(".".join(parts[:4]))):
                if not hmac.compare_digest(saved_state, state):
                    reason = "state_mismatch"
                elif time.time() - int(issued_at) > OAUTH_SESSION_SECONDS:
                    reason = "login_expired"
                else:
                    return nonce, verifier
        raise GoogleLoginRejected(400, "로그인 시간이 지났거나 잘못된 요청입니다. 다시 로그인해 주세요.", reason)

    # ---------- 마무리 ----------

    async def finish(self, data: GoogleCallback, cookie: str | None, origin: str) -> tuple[dict, MemberIdentity]:
        """성공하면 (Supabase 세션, 회원 신분)을 돌려줍니다. 토큰은 Controller 가 HttpOnly 쿠키로만 내려줍니다."""
        try:
            return await self._finish(data, cookie, origin)
        except HTTPException as error:
            # Google·Supabase·DB 장애는 각 Repository 가 상세를 남기므로 여기서는 service_error 로 묶습니다.
            reason = error.reason if isinstance(error, GoogleLoginRejected) else "service_error"
            logger.warning("google login rejected: reason=%s status=%s", reason, error.status_code)
            raise

    async def _finish(self, data: GoogleCallback, cookie: str | None, origin: str) -> tuple[dict, MemberIdentity]:
        nonce, verifier = self._read_cookie(cookie, data.state)
        tokens = await self.google.exchange_code(data.code, verifier, f"{origin}{CALLBACK_PATH}")
        id_token = str((tokens or {}).get("id_token") or "")
        if not id_token:
            raise GoogleLoginRejected(401, LOGIN_FAILED_MESSAGE, "code_exchange_failed")
        email = self._verified_email(id_token, self._hash_nonce(nonce))
        user_id = await self._registered_user_id(email)

        body = {"provider": "google", "id_token": id_token, "nonce": nonce}
        if tokens and tokens.get("access_token"):
            body["access_token"] = tokens["access_token"]
        result = await self.auth.repository.auth_api("POST", "token?grant_type=id_token", body=body)
        if not result.is_success:
            logger.warning(
                "google login: session rejected status=%s code=%s", result.status_code, self.google.error_code(result)
            )
            raise GoogleLoginRejected(401, LOGIN_FAILED_MESSAGE, "session_rejected")
        session = result.json()
        user = session.get("user") or {}
        # 미리 확인한 바로 그 회원의 세션이 아니면 쓰지 않습니다. 확인하는 사이 차단된 경우도 여기서 막습니다.
        same_user = str(user.get("id") or "") == user_id
        member = await self.auth.resolve_member(user) if same_user else None
        if not member or member.role not in MEMBERSHIP_ROLES:
            await self.auth._revoke_session(session.get("access_token"))
            reason = "member_changed" if same_user else "session_user_mismatch"
            raise GoogleLoginRejected(403, NOT_MEMBER_MESSAGE, reason)
        return session, member

    def _verified_email(self, id_token: str, expected_nonce: str) -> str:
        claims = self.auth.token_claims(id_token)
        client_id, _ = self.google.client()
        now = time.time()
        expires_at, issued_at = claims.get("exp"), claims.get("iat")
        checks = {
            "issuer": claims.get("iss") in GOOGLE_ISSUERS,
            "audience": claims.get("aud") == client_id and claims.get("azp", client_id) == client_id,
            "expired": isinstance(expires_at, int) and expires_at > now - CLOCK_SKEW_SECONDS,
            "issued_at": isinstance(issued_at, int) and issued_at < now + CLOCK_SKEW_SECONDS,
            "nonce": claims.get("nonce") == expected_nonce,
            "subject": bool(claims.get("sub")),
        }
        failed = next((name for name, passed in checks.items() if not passed), None)
        if failed:
            raise GoogleLoginRejected(401, LOGIN_FAILED_MESSAGE, f"token_{failed}")
        email = str(claims.get("email") or "").strip().lower()
        if not email or claims.get("email_verified") is not True:
            raise GoogleLoginRejected(
                403, "이메일 인증이 끝난 Google 계정으로 로그인해 주세요.", "google_email_unverified"
            )
        return email

    async def _registered_user_id(self, email: str) -> str:
        """사전 등록되어 있고 활성화된 회원만 통과합니다."""
        user = await self.auth.access_repository.find_user_by_email(email)
        if not user:
            raise GoogleLoginRejected(403, NOT_MEMBER_MESSAGE, "not_registered")
        # 이메일 확인이 안 된 계정은 Google 계정과 연결하지 않습니다(계정 선점 방지).
        if not user.get("email_confirmed_at"):
            raise GoogleLoginRejected(403, NOT_MEMBER_MESSAGE, "member_email_unconfirmed")
        member = await self.auth.resolve_member(user)
        if not member:
            raise GoogleLoginRejected(403, NOT_MEMBER_MESSAGE, "member_inactive")
        if member.role not in MEMBERSHIP_ROLES:
            raise GoogleLoginRejected(403, "관리자 계정은 이메일과 비밀번호로 로그인해 주세요.", "staff_account")
        if member.must_change_password:
            # 초대만 받은 상태: 기존 초대 절차(첫 비밀번호 설정)를 마쳐야 활성 회원입니다.
            raise GoogleLoginRejected(
                403, "초대 메일의 링크에서 첫 비밀번호를 설정한 뒤 이용해 주세요.", "first_password_required"
            )
        return member.user_id
