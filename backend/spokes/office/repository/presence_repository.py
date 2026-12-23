import logging
import os
from typing import Any

import httpx
from fastapi import HTTPException

# 접속 상태 데이터 접근: office_presence 함수(마이그레이션: backend/migrations/20261225_office_presence.sql).
# service_role 키를 가진 백엔드만 호출합니다.
TIMEOUT_SECONDS = 5
MISSING_OBJECT_CODES = {"PGRST202", "PGRST205", "42P01"}

logger = logging.getLogger("uvicorn.error")


class PresenceNotReadyError(Exception):
    """DB 함수가 아직 없음(마이그레이션 적용 전)."""


class PresenceRuleError(Exception):
    """DB 함수가 규칙에 따라 거부함(예: OWNER·ADMIN 이 아님)."""


class PresenceRepository:
    """Data access: DB 함수 호출 결과만 돌려줍니다. 원시 오류 응답은 내보내지 않습니다."""

    def __init__(self):
        pass

    async def call(self, function_name: str, params: dict[str, Any]) -> Any:
        url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        if not url or not key:
            raise HTTPException(503, "접속 상태를 확인할 수 없습니다.")
        headers = {"apikey": key}
        if not key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {key}"
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                result = await client.post(f"{url}/rest/v1/rpc/{function_name}", headers=headers, json=params)
        except httpx.RequestError as error:
            logger.warning("presence request failed: %s", type(error).__name__)
            raise HTTPException(503, "접속 상태를 확인할 수 없습니다.") from None
        code = self._code(result)
        if result.status_code == 404 and code in MISSING_OBJECT_CODES:
            raise PresenceNotReadyError()
        if result.status_code == 400 and code == "P0001":
            raise PresenceRuleError()
        if not result.is_success:
            logger.warning("presence %s error: status=%s", function_name, result.status_code)
            raise HTTPException(503, "접속 상태를 확인할 수 없습니다.")
        if not result.content:
            return None
        try:
            return result.json()
        except ValueError:
            return None

    @staticmethod
    def _code(result: httpx.Response) -> str:
        try:
            payload = result.json()
        except ValueError:
            return ""
        return str(payload.get("code") or "") if isinstance(payload, dict) else ""
