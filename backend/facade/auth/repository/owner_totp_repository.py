import logging
import os
from typing import Any

import httpx
from fastapi import HTTPException

from ...config.facade_config import refresh_env
from .access_repository import AccessRepository
from .auth_repository import AuthRepository

ENABLED_ENV = "OWNER_ACCESS_ENABLED"
SETUP_CODE_ENV = "OWNER_TOTP_SETUP_CODE"
# 짧은 코드는 추측할 수 있어 받지 않습니다.
SETUP_CODE_MIN_LENGTH = 32
METADATA_KEY = "owner_totp"
WRONG_CODE_ERROR = "mfa_verification_failed"
MISSING_FACTOR_ERROR = "mfa_factor_not_found"
TIMEOUT_SECONDS = 10
UNAVAILABLE_MESSAGE = "인증 서버에서 Google OTP를 처리하지 못했습니다. 잠시 후 다시 시도해 주세요."

logger = logging.getLogger("uvicorn.error")


class OwnerTotpRepository:
    """Data access: Supabase Auth 의 TOTP MFA API. 인증번호·OTP 비밀키·토큰·원시 오류 응답은 로그에 남기지 않습니다."""

    def __init__(self, auth: AuthRepository | None = None, access: AccessRepository | None = None):
        self.auth = auth or AuthRepository()
        self.access = access or AccessRepository()

    @staticmethod
    def enabled() -> bool:
        """비어 있거나 false 일 때만 꺼집니다. 오타 같은 다른 값은 보호가 풀리지 않도록 켜진 것으로 봅니다."""
        refresh_env()
        return os.getenv(ENABLED_ENV, "").strip().lower() not in ("", "false")

    @staticmethod
    def setup_code() -> str | None:
        """등록·분실 복구 때만 넣는 서버 설정 코드. 없거나 짧으면 None 입니다."""
        refresh_env()
        value = os.getenv(SETUP_CODE_ENV, "").strip()
        if value and len(value) < SETUP_CODE_MIN_LENGTH:
            logger.error("owner totp is misconfigured: %s is too short", SETUP_CODE_ENV)
        return value if len(value) >= SETUP_CODE_MIN_LENGTH else None

    @staticmethod
    def _rejected(action: str, result: httpx.Response) -> HTTPException:
        logger.warning("owner totp %s rejected: status=%s code=%s", action, result.status_code, error_code(result))
        return HTTPException(502, UNAVAILABLE_MESSAGE)

    async def enroll(self, access_token: str, friendly_name: str, issuer: str) -> dict[str, Any]:
        result = await self.auth.auth_api("POST", "factors", token=access_token, body={
            "factor_type": "totp", "friendly_name": friendly_name, "issuer": issuer,
        })
        if not result.is_success:
            raise self._rejected("enroll", result)
        return result.json()

    async def verify(self, access_token: str, factor_id: str, code: str) -> dict[str, Any] | None:
        """맞으면 aal2 로 올라간 새 세션, 인증번호가 틀리면 None.

        Supabase 는 challenge 와 verify 의 접속 IP 가 같은지 봅니다. 서버리스에서는 연결마다 나가는 IP 가 다를 수 있어
        두 요청을 한 연결로 보냅니다.
        """
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            challenge = await self.auth.auth_api(
                "POST", f"factors/{factor_id}/challenge", token=access_token, body={}, client=client
            )
            if error_code(challenge) == MISSING_FACTOR_ERROR:
                # 등록하는 사이 다른 곳에서 기존 OTP 로 인증하면 Supabase 가 확인 전인 새 OTP 를 지웁니다.
                raise HTTPException(409, "등록 중이던 OTP가 취소되었습니다. 처음부터 다시 등록해 주세요.")
            if not challenge.is_success:
                raise self._rejected("challenge", challenge)
            result = await self.auth.auth_api(
                "POST", f"factors/{factor_id}/verify", token=access_token,
                body={"challenge_id": challenge.json()["id"], "code": code}, client=client,
            )
        if result.is_success:
            return result.json()
        if error_code(result) == WRONG_CODE_ERROR:
            return None
        raise self._rejected("verify", result)

    async def revoke_other_sessions(self, access_token: str) -> None:
        result = await self.auth.auth_api("POST", "logout?scope=others", token=access_token)
        if not result.is_success:
            raise self._rejected("session revoke", result)

    # ---------- service_role 전용 ----------

    async def find_user(self, user_id: str) -> dict[str, Any]:
        return await self.access.find_auth_user(user_id)

    async def delete_factor(self, user_id: str, factor_id: str) -> None:
        await self.access.delete_factor(user_id, factor_id)

    async def save_registration(self, user_id: str, registration: dict[str, str]) -> None:
        """app_metadata 는 service_role 만 바꿀 수 있어, 사용자가 직접 만든 OTP 를 승인된 것으로 꾸밀 수 없습니다."""
        await self.access.update_auth_user(user_id, {"app_metadata": {METADATA_KEY: registration}})


def error_code(result: httpx.Response) -> str:
    """Supabase 의 고정된 오류 코드만 꺼냅니다(설명 문구는 버림)."""
    try:
        payload = result.json()
    except ValueError:
        return "unknown"
    code = payload.get("error_code") if isinstance(payload, dict) else None
    return code if isinstance(code, str) and code.isascii() and code.replace("_", "").isalnum() else "unknown"
