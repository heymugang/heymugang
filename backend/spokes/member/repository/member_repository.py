import logging
import os
from typing import Any

import httpx
from fastapi import HTTPException

# 회원 관리 데이터 접근: Supabase Auth Admin API(계정)와 member_profiles 조회·변경 함수.
# service_role 키를 가진 백엔드만 호출합니다(마이그레이션: backend/migrations/20261222_member_rbac.sql).
PROFILE_COLUMNS = (
    "user_id,role,real_name,display_name,team_name,character_key,login_allowed,must_change_password,created_at"
)
TIMEOUT_SECONDS = 10
USERS_PER_PAGE = 200
UNAVAILABLE_MESSAGE = "회원 정보를 처리하지 못했습니다. 잠시 후 다시 시도해 주세요."

logger = logging.getLogger("uvicorn.error")


class MemberRuleError(Exception):
    """DB 함수·Supabase Auth 가 규칙에 따라 거부한 요청. code 는 구분용이며 사용자에게 그대로 보이지 않습니다."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class MemberRepository:
    """Data access: 원본 행만 돌려줍니다. 비밀번호·원시 오류 응답은 로그에 남기지 않습니다."""

    def __init__(self):
        pass

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        if not url or not key:
            raise HTTPException(503, "백엔드의 SUPABASE_SERVICE_ROLE_KEY 환경 변수를 확인하세요.")
        headers = {"apikey": key}
        if not key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {key}"
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                return await client.request(method, f"{url}/{path}", headers=headers, **kwargs)
        except httpx.RequestError as error:
            logger.warning("member repository request failed: %s", type(error).__name__)
            raise HTTPException(502, "Supabase 서버에 연결할 수 없습니다.") from None

    @staticmethod
    def _payload(result: httpx.Response) -> dict[str, Any]:
        try:
            payload = result.json()
        except ValueError:
            return {}
        return payload if isinstance(payload, dict) else {}

    def _raise_unavailable(self, result: httpx.Response, action: str) -> None:
        if not result.is_success:
            logger.warning("member repository %s error: status=%s", action, result.status_code)
            raise HTTPException(502, UNAVAILABLE_MESSAGE)

    # ---------- 계정(Supabase Auth) ----------

    async def find_users(self) -> list[dict[str, Any]]:
        users: list[dict[str, Any]] = []
        page = 1
        while True:
            result = await self._request(
                "GET", "auth/v1/admin/users", params={"page": page, "per_page": USERS_PER_PAGE}
            )
            self._raise_unavailable(result, "find users")
            batch = self._payload(result).get("users") or []
            users.extend(batch)
            if len(batch) < USERS_PER_PAGE:
                return users
            page += 1

    async def insert_user(self, email: str, password: str) -> str:
        """이메일 확인이 끝난 계정을 만듭니다(확인 메일을 보내지 않음). 만든 계정의 UUID 를 돌려줍니다."""
        result = await self._request(
            "POST", "auth/v1/admin/users", json={"email": email, "password": password, "email_confirm": True}
        )
        self._raise_password_rule(result)
        self._raise_unavailable(result, "insert user")
        return str(self._payload(result)["id"])

    async def update_user_password(self, user_id: str, password: str) -> None:
        result = await self._request("PUT", f"auth/v1/admin/users/{user_id}", json={"password": password})
        self._raise_password_rule(result)
        self._raise_unavailable(result, "update password")

    def _raise_password_rule(self, result: httpx.Response) -> None:
        code = self._payload(result).get("error_code")
        if code in ("email_exists", "weak_password"):
            raise MemberRuleError(str(code))

    # ---------- 회원 프로필 ----------

    async def find_profiles(self) -> list[dict[str, Any]]:
        result = await self._request("GET", "rest/v1/member_profiles", params={"select": PROFILE_COLUMNS})
        self._raise_unavailable(result, "find profiles")
        rows = result.json()
        return rows if isinstance(rows, list) else []

    async def call_rule(self, function_name: str, params: dict[str, Any]) -> None:
        """권한 검사와 감사 로그 기록을 함께 하는 DB 함수를 호출합니다. 규칙 위반이면 MemberRuleError 를 올립니다."""
        result = await self._request("POST", f"rest/v1/rpc/{function_name}", json=params)
        if result.status_code == 400:
            payload = self._payload(result)
            if payload.get("code") == "P0001":
                raise MemberRuleError(str(payload.get("message") or ""))
        self._raise_unavailable(result, function_name)
