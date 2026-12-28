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
PROFILE_COLUMNS = "user_id,role,display_name,login_allowed,character_key,must_change_password"
TIMEOUT_SECONDS = 5
USERS_PER_PAGE = 200
MISSING_FUNCTION_CODE = "PGRST202"

logger = logging.getLogger("uvicorn.error")


class AccessRepository:
    """Data access: 회원 프로필·로그인 실패 기록을 Supabase REST·RPC 로 읽고 씁니다. 원본 행만 돌려줍니다."""

    def __init__(self):
        # true: DB 에 auth_login_reserve 가 아직 없어 이번 요청은 기존 함수로 셉니다(20261223_login_attempt_limit.sql 적용 전).
        self._legacy_limit = False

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

    async def _request(self, method: str, path: str, *, missing_ok: bool = False, **kwargs: Any) -> httpx.Response | None:
        """missing_ok: DB 함수가 아직 없으면(PGRST202) 오류 대신 None 을 돌려줍니다."""
        url, headers = self._config()
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                result = await client.request(method, f"{url}/{path}", headers=headers, **kwargs)
        except httpx.RequestError as error:
            logger.warning("access repository request failed: %s", type(error).__name__)
            raise HTTPException(503, "회원 권한을 확인할 수 없습니다. 잠시 후 다시 시도해 주세요.") from None
        if missing_ok and result.status_code == 404 and self._error_code(result) == MISSING_FUNCTION_CODE:
            return None
        if not result.is_success:
            # 원시 오류 응답은 내보내지 않고 상태 코드만 기록합니다.
            logger.warning("access repository error: path=%s status=%s", path.split("?")[0], result.status_code)
            raise HTTPException(503, "회원 권한을 확인할 수 없습니다. 잠시 후 다시 시도해 주세요.")
        return result

    @staticmethod
    def _error_code(result: httpx.Response) -> str:
        try:
            payload = result.json()
        except ValueError:
            return ""
        return str(payload.get("code") or "") if isinstance(payload, dict) else ""

    async def find_profile(self, user_id: str) -> dict[str, Any] | None:
        result = await self._request(
            "GET",
            f"rest/v1/{PROFILE_TABLE}",
            params={"user_id": f"eq.{user_id}", "select": PROFILE_COLUMNS, "limit": "1"},
        )
        rows = result.json()
        return rows[0] if isinstance(rows, list) and rows else None

    async def find_user_by_email(self, email: str) -> dict[str, Any] | None:
        """이메일이 정확히 같은 Supabase Auth 계정(대소문자 무시). 조회만 하고 계정을 만들지 않습니다."""
        page = 1
        while True:
            result = await self._request(
                "GET", "auth/v1/admin/users", params={"page": page, "per_page": USERS_PER_PAGE}
            )
            users = result.json().get("users") or []
            for user in users:
                if str(user.get("email") or "").lower() == email:
                    return user
            if len(users) < USERS_PER_PAGE:
                return None
            page += 1

    # ---------- OWNER 의 Google OTP(Supabase Auth Admin API) ----------

    async def find_auth_user(self, user_id: str) -> dict[str, Any]:
        """계정의 app_metadata 와 등록된 OTP 목록(factors). OTP 비밀키는 Supabase 가 응답에 넣지 않습니다."""
        return (await self._request("GET", f"auth/v1/admin/users/{user_id}")).json()

    async def update_auth_user(self, user_id: str, changes: dict[str, Any]) -> None:
        await self._request("PUT", f"auth/v1/admin/users/{user_id}", json=changes)

    async def delete_factor(self, user_id: str, factor_id: str) -> None:
        await self._request("DELETE", f"auth/v1/admin/users/{user_id}/factors/{factor_id}")

    # ---------- 로그인 시도 제한: begin → (틀리면) fail / (맞으면) release ----------

    async def begin_attempt(
        self, account_key: str, ip_key: str, window_seconds: int, account_limit: int, ip_limit: int
    ) -> bool:
        """한도를 넘었으면 True. 아니면 시도를 먼저 기록해 동시 요청도 한도를 넘지 못하게 합니다."""
        params = {
            "account_key": account_key,
            "ip_key": ip_key,
            "window_seconds": window_seconds,
            "account_limit": account_limit,
            "ip_limit": ip_limit,
        }
        result = await self._request("POST", "rest/v1/rpc/auth_login_reserve", missing_ok=True, json=params)
        if result is None:
            self._legacy_limit = True
            logger.warning("login limit: auth_login_reserve is missing, using the previous functions")
            result = await self._request("POST", "rest/v1/rpc/auth_login_blocked", json=params)
        # 예상하지 못한 응답은 막힌 것으로 봅니다(기본 거부).
        return result.json() is not False

    async def fail_attempt(self, account_key: str, ip_key: str) -> None:
        """실패 확정. 새 방식은 begin_attempt 가 이미 기록했습니다."""
        if self._legacy_limit:
            await self._request(
                "POST", "rest/v1/rpc/auth_login_record_failure", json={"account_key": account_key, "ip_key": ip_key}
            )

    async def release_attempt(self, account_key: str, ip_key: str, *, clear_account: bool) -> None:
        """실패가 아닌 시도의 기록을 되돌립니다. clear_account: 비밀번호가 맞았으므로 이전 실패 기록도 지웁니다."""
        if not self._legacy_limit:
            await self._request(
                "POST",
                "rest/v1/rpc/auth_login_release",
                json={"account_key": account_key, "ip_key": ip_key, "clear_account": clear_account},
            )
        elif clear_account:
            await self._request("POST", "rest/v1/rpc/auth_login_clear", json={"account_key": account_key})

    async def complete_password_change(self, user_id: str) -> None:
        await self._request("POST", "rest/v1/rpc/member_complete_password_change", json={"target": user_id})
