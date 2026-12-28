import base64
import hashlib
import hmac
import logging
import secrets
import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import HTTPException

from ..model.auth_model import (
    MemberIdentity,
    OwnerAccessStatus,
    OwnerTotpCode,
    OwnerTotpSetup,
    OwnerTotpSetupResult,
)
from ..repository.owner_totp_repository import METADATA_KEY, OwnerTotpRepository
from .auth_service import LOGIN_ACCOUNT_LIMIT, LOGIN_IP_LIMIT, LOGIN_WINDOW_SECONDS, ROLE_OWNER, AuthService

logger = logging.getLogger("uvicorn.error")

# OTP 등록을 시작한 브라우저와 등록 중인 OTP 를 확인하는 서명 쿠키
OWNER_TOTP_COOKIE = "naebiseo_owner_totp"
OWNER_TOTP_SETUP_SECONDS = 10 * 60
# 인증번호를 입력한 뒤 최고관리자 기능을 쓸 수 있는 시간
OWNER_TOTP_SECONDS = 60 * 60
CLOCK_SKEW_SECONDS = 60
# Google Authenticator 에 보이는 서비스 이름
TOTP_ISSUER = "HeyMugang"
REQUIRED_MESSAGE = "최고관리자 추가 인증이 필요합니다. 최고관리자 페이지를 새로고침해 인증해 주세요."
WRONG_CODE_MESSAGE = "인증번호가 맞지 않습니다. 앱에 새로 표시된 6자리 번호를 입력해 주세요."


class OwnerTotpService:
    """Use case: OWNER 전용 2차 인증. Google OTP(Supabase Auth TOTP MFA)의 등록·재설정·확인.

    - 기존 OWNER 로그인을 대신하지 않습니다. OWNER 로 로그인한 요청에만 추가로 요구합니다.
    - 백엔드가 요청마다 확인하므로 어떤 도메인으로 호출해도 같은 검사를 받습니다.
    - OWNER_ACCESS_ENABLED 가 꺼져 있으면 아무것도 요구하지 않습니다(기본값).
    - 확인을 마친 세션은 Supabase 가 aal2 토큰으로 바꿔 줍니다. 별도의 인증 쿠키는 두지 않습니다.
    - 비밀번호만 아는 사람이 자기 OTP 를 등록할 수 없도록, 등록에는 서버 설정 코드나 지금 쓰는 OTP 가 필요합니다.
    - Supabase 에 직접 OTP 를 등록해도 이 백엔드가 승인한 OTP(app_metadata)가 아니면 인정하지 않습니다.
    """

    def __init__(self, auth: AuthService | None = None, repository: OwnerTotpRepository | None = None):
        self.auth = auth or AuthService()
        self.repository = repository or OwnerTotpRepository()

    # ---------- 요청마다 확인 ----------

    def require(self, member: MemberIdentity, access_token: str | None) -> None:
        """OWNER 가 아니거나 기능이 꺼져 있으면 통과. 켜져 있으면 유효한 추가 인증이 있어야 합니다."""
        if member.role != ROLE_OWNER or not self.repository.enabled():
            return
        if not self.remaining_seconds(member, access_token or ""):
            raise HTTPException(403, REQUIRED_MESSAGE)

    def status(self, member: MemberIdentity, access_token: str) -> OwnerAccessStatus:
        required = self.repository.enabled()
        return OwnerAccessStatus(
            required=required,
            expires_in=self.remaining_seconds(member, access_token) if required else 0,
            totp_registered=bool(member.totp_factor_id),
        )

    def remaining_seconds(self, member: MemberIdentity, access_token: str) -> int:
        """남은 인증 시간. access_token 은 authenticate 가 이번 요청에서 Supabase 로 검증한 토큰입니다."""
        claims = self.auth.token_claims(access_token)
        if not member.totp_factor_id or claims.get("aal") != "aal2":
            return 0
        methods = claims.get("amr")
        verified_at = max(
            (
                entry["timestamp"] for entry in (methods if isinstance(methods, list) else [])
                if isinstance(entry, dict) and entry.get("method") == "totp" and type(entry.get("timestamp")) is int
            ),
            default=0,
        )
        now = int(time.time())
        if verified_at > now + CLOCK_SKEW_SECONDS:
            return 0
        return min(OWNER_TOTP_SECONDS, max(0, verified_at + OWNER_TOTP_SECONDS - now))

    # ---------- 인증번호 확인 ----------

    async def verify(
        self, member: MemberIdentity, access_token: str, data: OwnerTotpCode, client_ip: str
    ) -> dict[str, Any]:
        """성공하면 aal2 로 올라간 새 세션을 돌려줍니다. 토큰은 Controller 가 HttpOnly 쿠키로만 내려줍니다."""
        if not member.totp_factor_id:
            raise HTTPException(409, "등록된 Google OTP가 없습니다. 먼저 OTP를 등록해 주세요.")
        session = await self._verified_session(member, access_token, member.totp_factor_id, data.code, client_ip)
        logger.info("owner totp granted")
        return session

    async def _verified_session(
        self, member: MemberIdentity, access_token: str, factor_id: str, code: str, client_ip: str
    ) -> dict[str, Any]:
        session = await self._limited(
            member, client_ip, lambda: self.repository.verify(access_token, factor_id, code), WRONG_CODE_MESSAGE
        )
        if self.auth.token_claims(session["access_token"]).get("aal") != "aal2":
            logger.error("owner totp verify returned a session without aal2")
            raise HTTPException(502, "Google OTP 인증 결과를 확인할 수 없습니다.")
        return session

    async def _limited(
        self,
        member: MemberIdentity,
        client_ip: str,
        check: Callable[[], Awaitable[dict[str, Any] | None]],
        failed_message: str,
    ) -> dict[str, Any]:
        """로그인과 같은 횟수 제한(15분에 5회). 이미 비밀번호를 통과한 요청이므로 IP 를 바꿔도 회원 단위로 셉니다."""
        access = self.repository.access
        keys = self.auth.pseudonym("t", member.user_id), self.auth.pseudonym("i", client_ip)
        if await access.begin_attempt(*keys, LOGIN_WINDOW_SECONDS, LOGIN_ACCOUNT_LIMIT, LOGIN_IP_LIMIT):
            raise HTTPException(429, "인증 시도가 너무 많습니다. 15분 뒤에 다시 시도해 주세요.")
        try:
            result = await check()
        except HTTPException:
            # 인증 서버 장애는 틀린 번호가 아니므로 횟수에 넣지 않습니다.
            await access.release_attempt(*keys, clear_account=False)
            raise
        if result is None:
            await access.fail_attempt(*keys)
            logger.warning("owner totp rejected")
            raise HTTPException(400, failed_message)
        await access.release_attempt(*keys, clear_account=True)
        return result

    # ---------- 등록·재설정 ----------

    async def setup(
        self, member: MemberIdentity, access_token: str, data: OwnerTotpSetup, client_ip: str
    ) -> tuple[dict[str, Any] | None, str, OwnerTotpSetupResult]:
        """(지금 쓰는 OTP 로 확인했으면 새 세션, 등록 확인용 쿠키, QR 코드)를 돌려줍니다.

        - code: 지금 쓰는 OTP 로 확인합니다. 새 OTP 확인이 끝날 때까지 기존 OTP 를 그대로 둡니다.
        - setup_code: 최초 등록·분실 복구. 등록된 OTP 를 모두 지우고 시작합니다.
        """
        session = None
        if data.code:
            session = await self.verify(member, access_token, OwnerTotpCode(code=data.code), client_ip)
            access_token = session["access_token"]
        user = await self.repository.find_user(member.user_id)
        if not data.code:
            await self._limited(
                member, client_ip, lambda: self._check_setup_code(user, data.setup_code or ""),
                "설정 코드가 맞지 않거나 이미 사용한 코드입니다.",
            )
        for factor in user.get("factors") or []:
            if not data.code or factor.get("status") != "verified":
                await self.repository.delete_factor(member.user_id, factor["id"])

        enrolled = await self.repository.enroll(
            access_token, f"heymugang-owner-{secrets.token_hex(4)}", TOTP_ISSUER
        )
        image = base64.b64encode(enrolled["totp"]["qr_code"].encode()).decode()
        value = f"{enrolled['id']}.{int(time.time())}"
        logger.info("owner totp setup started")
        return (
            session,
            f"{value}.{self._sign_setup(member, access_token, value)}",
            OwnerTotpSetupResult(qr_code=f"data:image/svg+xml;base64,{image}", secret=enrolled["totp"]["secret"]),
        )

    async def _check_setup_code(self, user: dict[str, Any], value: str) -> dict[str, Any] | None:
        expected = self.repository.setup_code()
        if not expected:
            raise HTTPException(403, "서버에 OTP 설정 코드가 준비되지 않았습니다. 복구 절차를 확인해 주세요.")
        if not hmac.compare_digest(value.strip().encode(), expected.encode()):
            return None
        used = ((user.get("app_metadata") or {}).get(METADATA_KEY) or {}).get("used_setup_code")
        return None if used == self._setup_code_mark(expected) else user

    def _setup_code_mark(self, setup_code: str | None) -> str:
        return self.auth._sign(f"owner-totp-setup-code:{setup_code}") if setup_code else ""

    def _sign_setup(self, member: MemberIdentity, access_token: str, value: str) -> str:
        login = hashlib.sha256(access_token.encode()).hexdigest()
        return self.auth._sign(f"owner-totp:{member.user_id}|{login}|{value}")

    def _read_setup(self, member: MemberIdentity, access_token: str, cookie: str | None) -> str:
        """이 브라우저에서, 같은 로그인으로 시작한 등록인지 확인하고 등록 중인 OTP 의 ID 를 돌려줍니다."""
        parts = (cookie or "").split(".")
        if cookie and cookie.isascii() and len(parts) == 3:
            factor_id, issued_at, signature = parts
            expected = self._sign_setup(member, access_token, f"{factor_id}.{issued_at}")
            if hmac.compare_digest(signature, expected) and time.time() - int(issued_at) <= OWNER_TOTP_SETUP_SECONDS:
                return factor_id
        raise HTTPException(409, "등록 시간이 지났거나 잘못된 요청입니다. 처음부터 다시 등록해 주세요.")

    async def confirm(
        self, member: MemberIdentity, access_token: str, data: OwnerTotpCode, cookie: str | None, client_ip: str
    ) -> dict[str, Any]:
        """새 OTP 의 번호를 확인한 뒤 다른 OTP 와 다른 세션을 모두 지우고, 마지막에 승인된 OTP 로 기록합니다.

        중간에 실패하면 승인되지 않은 상태(차단)로 남고, 같은 화면에서 다시 확인할 수 있습니다.
        """
        factor_id = self._read_setup(member, access_token, cookie)
        session = await self._verified_session(member, access_token, factor_id, data.code, client_ip)
        user = await self.repository.find_user(member.user_id)
        for factor in user.get("factors") or []:
            if factor["id"] != factor_id:
                await self.repository.delete_factor(member.user_id, factor["id"])
        await self.repository.revoke_other_sessions(session["access_token"])
        await self.repository.save_registration(member.user_id, {
            "factor_id": factor_id,
            # 환경 변수를 지우는 것을 잊어도 같은 설정 코드를 다시 쓸 수 없게 합니다.
            "used_setup_code": self._setup_code_mark(self.repository.setup_code()),
        })
        logger.info("owner totp registered")
        return session
