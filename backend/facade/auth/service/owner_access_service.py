import base64
import hashlib
import hmac
import logging
import secrets
import time
from typing import Any
from urllib.parse import urlencode

import jwt
from fastapi import HTTPException

from ..model.auth_model import (
    MemberIdentity,
    OwnerAccessCallback,
    OwnerAccessResult,
    OwnerAccessReturn,
    OwnerAccessStatus,
)
from ..repository.owner_access_repository import OwnerAccessRepository, OwnerAccessSettings
from .auth_service import ROLE_OWNER, AuthService
from .owner_totp_service import OwnerTotpService

logger = logging.getLogger("uvicorn.error")

# 추가 인증을 마쳤다는 서명 쿠키와, 인증을 시작한 브라우저를 확인하는 쿠키
OWNER_ACCESS_COOKIE = "naebiseo_owner_access"
OWNER_OAUTH_COOKIE = "naebiseo_owner_oauth"
OWNER_ACCESS_SECONDS = 60 * 60
OWNER_OAUTH_SECONDS = 10 * 60
# Cloudflare Access 의 Redirect URL 에 프론트엔드 주소마다 이 경로를 붙여 등록합니다.
OWNER_CALLBACK_PATH = "/auth/owner-callback"
# 인증 뒤 돌아갈 화면. 정해진 화면만 허용해 외부 주소로 보낼 수 없게 합니다.
RETURN_PATHS: dict[OwnerAccessReturn, str] = {
    "owner": "/admin/owner",
    "saju": "/admin/saju",
    "account": "/account",
}
CLOCK_SKEW_SECONDS = 60
# PyJWT 오류 → 로그 사유. 여기에 없는 오류(서명·키·형식)는 모두 token_signature 입니다.
TOKEN_ERROR_REASONS: tuple[tuple[type[jwt.PyJWTError], str], ...] = (
    (jwt.InvalidIssuerError, "token_issuer"),
    (jwt.InvalidAudienceError, "token_audience"),
    (jwt.ExpiredSignatureError, "token_expired"),
    (jwt.ImmatureSignatureError, "token_issued_at"),
    (jwt.MissingRequiredClaimError, "token_claims"),
)
FAILED_MESSAGE = "Cloudflare 추가 인증에 실패했습니다. 다시 시도해 주세요."
REQUIRED_MESSAGE = "최고관리자 추가 인증이 필요합니다. 최고관리자 페이지를 새로고침해 인증해 주세요."
NOT_USED_MESSAGE = "Cloudflare 추가 인증을 사용하지 않는 상태입니다."


class OwnerAccessRejected(HTTPException):
    """reason: 서버 로그에만 남기는 고정된 사유 코드. 이메일·회원 ID·토큰은 넣지 않습니다."""

    def __init__(self, status_code: int, detail: str, reason: str):
        super().__init__(status_code, detail)
        self.reason = reason


class OwnerAccessService:
    """Use case: OWNER 전용 2차 인증. 방식(OWNER_ACCESS_METHOD)에 따라 Cloudflare Access 또는 Google OTP 를 확인합니다.

    - 기존 OWNER 로그인을 대신하지 않습니다. OWNER 로 로그인한 요청에만 추가로 요구합니다.
    - 인증 결과는 OWNER 의 UUID 와 지금 로그인한 세션에 묶습니다. 다른 계정이나 다른 로그인에서는 쓸 수 없습니다.
    - 백엔드가 요청마다 확인하므로 어떤 도메인으로 호출해도 같은 검사를 받습니다.
    - OWNER_ACCESS_ENABLED 가 꺼져 있으면 아무것도 요구하지 않습니다(기본값).
    """

    def __init__(self, auth: AuthService | None = None, repository: OwnerAccessRepository | None = None):
        self.auth = auth or AuthService()
        self.repository = repository or OwnerAccessRepository()

    # ---------- 요청마다 확인 ----------

    def _proof(self, member: MemberIdentity, access_token: str, expires_at: int) -> str:
        """허용 이메일이나 Cloudflare 앱을 바꾸면 이전에 발급한 인증도 함께 무효가 됩니다."""
        settings = self.repository.settings()
        session = hashlib.sha256(access_token.encode()).hexdigest()
        parts = (member.user_id, session, settings.issuer, settings.email, str(expires_at))
        return f"{expires_at}.{self.auth._sign('owner-access:' + '|'.join(parts))}"

    def _remaining_seconds(self, member: MemberIdentity, access_token: str, cookie: str | None) -> int:
        """지금 고른 방식의 인증만 인정합니다. 다른 방식으로 받은 인증은 0 입니다."""
        if self.repository.method() == "totp":
            return OwnerTotpService(self.auth).remaining_seconds(member, access_token)
        expires_text = (cookie or "").split(".", 1)[0]
        if not cookie or not cookie.isascii() or not expires_text.isdigit() or len(expires_text) > 10:
            return 0
        if not hmac.compare_digest(cookie, self._proof(member, access_token, int(expires_text))):
            return 0
        return max(0, int(expires_text) - int(time.time()))

    def require(self, member: MemberIdentity, access_token: str | None, cookie: str | None) -> None:
        """OWNER 가 아니거나 기능이 꺼져 있으면 통과. 켜져 있으면 유효한 추가 인증이 있어야 합니다."""
        if member.role != ROLE_OWNER or not self.repository.enabled():
            return
        if not self._remaining_seconds(member, access_token or "", cookie):
            raise HTTPException(403, REQUIRED_MESSAGE)

    def status(self, member: MemberIdentity, access_token: str, cookie: str | None) -> OwnerAccessStatus:
        if not self.repository.enabled():
            return OwnerAccessStatus(
                required=False, expires_in=0, method="cloudflare", totp_registered=bool(member.totp_factor_id)
            )
        return OwnerAccessStatus(
            required=True,
            expires_in=self._remaining_seconds(member, access_token, cookie),
            method=self.repository.method(),
            totp_registered=bool(member.totp_factor_id),
        )

    def _uses_cloudflare(self) -> bool:
        return self.repository.enabled() and self.repository.method() == "cloudflare"

    # ---------- 시작 ----------

    def _sign_state(self, member: MemberIdentity, access_token: str, value: str) -> str:
        session = hashlib.sha256(access_token.encode()).hexdigest()
        return self.auth._sign(f"owner-oauth:{member.user_id}|{session}|{value}")

    def start(
        self, member: MemberIdentity, access_token: str, return_to: OwnerAccessReturn, origin: str
    ) -> tuple[str, str]:
        """(Cloudflare 인증 주소, 브라우저 확인용 HttpOnly 쿠키 값). origin 은 require_frontend 가 허용한 값입니다."""
        if not self._uses_cloudflare():
            raise HTTPException(409, NOT_USED_MESSAGE)
        settings = self.repository.settings()
        state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        query = urlencode({
            "client_id": settings.client_id,
            "redirect_uri": f"{origin}{OWNER_CALLBACK_PATH}",
            "response_type": "code",
            "scope": "openid email",
            "state": state,
            "nonce": nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        })
        value = f"{state}.{nonce}.{verifier}.{return_to}.{int(time.time())}"
        cookie = f"{value}.{self._sign_state(member, access_token, value)}"
        return f"{settings.issuer}/authorization?{query}", cookie

    # ---------- 마무리 ----------

    async def finish(
        self, member: MemberIdentity, access_token: str, data: OwnerAccessCallback, cookie: str | None, origin: str
    ) -> tuple[str, OwnerAccessResult]:
        """성공하면 (추가 인증 쿠키 값, 돌아갈 화면)을 돌려줍니다."""
        try:
            result = await self._finish(member, access_token, data, cookie, origin)
        except HTTPException as error:
            reason = error.reason if isinstance(error, OwnerAccessRejected) else "service_error"
            logger.warning("owner access rejected: reason=%s status=%s", reason, error.status_code)
            raise
        logger.info("owner access granted")
        return result

    async def _finish(
        self, member: MemberIdentity, access_token: str, data: OwnerAccessCallback, cookie: str | None, origin: str
    ) -> tuple[str, OwnerAccessResult]:
        nonce, verifier, return_to = self._read_state(member, access_token, cookie, data.state)
        if not self._uses_cloudflare():
            raise OwnerAccessRejected(409, NOT_USED_MESSAGE, "disabled")
        settings = self.repository.settings()
        tokens = await self.repository.exchange_code(settings, data.code, verifier, f"{origin}{OWNER_CALLBACK_PATH}")
        id_token = (tokens or {}).get("id_token")
        if not isinstance(id_token, str) or not id_token:
            raise OwnerAccessRejected(401, FAILED_MESSAGE, "code_exchange_failed")
        self._verify_claims(settings, await self._verified_claims(settings, id_token), nonce)
        proof = self._proof(member, access_token, int(time.time()) + OWNER_ACCESS_SECONDS)
        return proof, OwnerAccessResult(return_path=RETURN_PATHS[return_to])

    def _read_state(
        self, member: MemberIdentity, access_token: str, cookie: str | None, state: str
    ) -> tuple[str, str, OwnerAccessReturn]:
        """이 브라우저에서, 같은 OWNER 로그인으로 시작한 인증인지 확인합니다."""
        reason = "cookie_invalid" if cookie else "cookie_missing"
        parts = (cookie or "").split(".")
        if len(parts) == 6 and cookie and cookie.isascii() and state.isascii():
            saved_state, nonce, verifier, return_to, issued_at, signature = parts
            if hmac.compare_digest(signature, self._sign_state(member, access_token, ".".join(parts[:5]))):
                if not hmac.compare_digest(saved_state, state):
                    reason = "state_mismatch"
                elif time.time() - int(issued_at) > OWNER_OAUTH_SECONDS:
                    reason = "expired"
                else:
                    return nonce, verifier, return_to
        raise OwnerAccessRejected(400, "인증 시간이 지났거나 잘못된 요청입니다. 다시 인증해 주세요.", reason)

    async def _verified_claims(self, settings: OwnerAccessSettings, id_token: str) -> dict[str, Any]:
        """Cloudflare 공개키로 RS256 서명과 발급처·대상 앱·시간을 확인합니다. 다른 알고리즘(none, HS256 등)은 받지 않습니다."""
        try:
            key = await self.repository.find_key(settings, str(jwt.get_unverified_header(id_token).get("kid")))
            if not key:
                raise OwnerAccessRejected(401, FAILED_MESSAGE, "token_signature")
            return jwt.decode(
                id_token,
                jwt.PyJWK(key, algorithm="RS256"),
                algorithms=["RS256"],
                audience=settings.client_id,
                issuer=settings.issuer,
                leeway=CLOCK_SKEW_SECONDS,
                options={"require": ["iss", "aud", "exp", "iat", "sub"], "enforce_minimum_key_length": True},
            )
        except (jwt.PyJWTError, ValueError, TypeError) as error:
            reason = next((name for kind, name in TOKEN_ERROR_REASONS if isinstance(error, kind)), "token_signature")
            raise OwnerAccessRejected(401, FAILED_MESSAGE, reason) from None

    @staticmethod
    def _verify_claims(settings: OwnerAccessSettings, claims: dict[str, Any], nonce: str) -> None:
        """서명이 확인된 토큰이 이번 인증 요청의 것이고, 지정한 이메일의 것인지 확인합니다."""
        # PyJWT 는 대상 목록에 이 앱이 들어 있기만 하면 통과시키므로, 이 앱만을 위한 토큰인지 다시 봅니다.
        if claims["aud"] not in (settings.client_id, [settings.client_id]):
            raise OwnerAccessRejected(401, FAILED_MESSAGE, "token_audience")
        if claims.get("nonce") != nonce:
            raise OwnerAccessRejected(401, FAILED_MESSAGE, "token_nonce")
        if not claims["sub"]:
            raise OwnerAccessRejected(401, FAILED_MESSAGE, "token_subject")
        # Cloudflare 정책이 잘못 열려 있어도 지정한 이메일이 아니면 막습니다.
        email = str(claims.get("email") or "").strip().lower()
        if email != settings.email or claims.get("email_verified") is False:
            raise OwnerAccessRejected(403, "허용된 이메일이 아닙니다.", "email_not_allowed")
