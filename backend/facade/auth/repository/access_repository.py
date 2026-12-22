import logging
import os
from typing import Any

import httpx
from fastapi import HTTPException

from ...config.facade_config import refresh_env

# 회원 권한 확인용 데이터 접근: member_profiles 조회, 로그인 실패 제한 함수 호출.
# RLS 가 켜진 테이블·함수를 service_role 키를 가진 백엔드만 호출합니다(마이그레이션: backend/migrations/20261222_member_rbac.sql).
# 조회에 실패하면 권한을 확인할 수 없으므로 예외를 올려 접근을 거부합니다(기본 거부).
PROFILE_TABLE = "member_profiles"
PROFILE_COLUMNS = "user_id,role,display_name,login_allowed"
TIMEOUT_SECONDS = 5

logger = logging.getLogger("uvicorn.error")


class AccessRepository:
    """Data access: 회원 프로필·로그인 실패 기록을 Supabase REST·RPC 로 읽고 씁니다. 원본 행만 돌려줍니다."""

    def __init__(self):
        pass

    @staticmethod
    def _config() -> tuple[str, dict[str, str]]:
        refresh_env()
        url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        if not url or not key:
            raise HTTPException(503, "회원 권한을 확인할 수 없습니다. 잠시 후 다시 시도해 주세요.")
        headers = {"apikey": key}
        if not key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {key}"
        return url, headers

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        url, headers = self._config()
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                result = await client.request(method, f"{url}/{path}", headers=headers, **kwargs)
        except httpx.RequestError as error:
            logger.warning("access repository request failed: %s", type(error).__name__)
            raise HTTPException(503, "회원 권한을 확인할 수 없습니다. 잠시 후 다시 시도해 주세요.") from None
        if not result.is_success:
            # 원시 오류 응답은 내보내지 않고 상태 코드만 기록합니다.
            logger.warning("access repository error: path=%s status=%s", path.split("?")[0], result.status_code)
            raise HTTPException(503, "회원 권한을 확인할 수 없습니다. 잠시 후 다시 시도해 주세요.")
        return result

    async def find_profile(self, user_id: str) -> dict[str, Any] | None:
        result = await self._request(
            "GET",
            f"rest/v1/{PROFILE_TABLE}",
            params={"user_id": f"eq.{user_id}", "select": PROFILE_COLUMNS, "limit": "1"},
        )
        rows = result.json()
        return rows[0] if isinstance(rows, list) and rows else None

    async def login_blocked(
        self, account_key: str, ip_key: str, window_seconds: int, account_limit: int, ip_limit: int
    ) -> bool:
        result = await self._request(
            "POST",
            "rest/v1/rpc/auth_login_blocked",
            json={
                "account_key": account_key,
                "ip_key": ip_key,
                "window_seconds": window_seconds,
                "account_limit": account_limit,
                "ip_limit": ip_limit,
            },
        )
        return result.json() is True

    async def record_failure(self, account_key: str, ip_key: str) -> None:
        await self._request(
            "POST", "rest/v1/rpc/auth_login_record_failure", json={"account_key": account_key, "ip_key": ip_key}
        )

    async def clear_failures(self, account_key: str) -> None:
        await self._request("POST", "rest/v1/rpc/auth_login_clear", json={"account_key": account_key})
