import logging
import os
from typing import Any

import httpx
from fastapi import HTTPException

from ....use_cases.ports.persona_repository_port import PersonaRepositoryPort

# 사주 요청 현황 저장소(이전 backend/persona 의 SajuStoreService).
# Supabase 의 RLS 가 켜진 테이블에 저장하고, service_role 키를 가진 백엔드만 접근합니다.
# 마이그레이션: backend/migrations/20261221_saju_requests.sql
REQUESTS_TABLE = "saju_requests"
REQUEST_COLUMNS = "id,requested_at,status,completed_at"
TIMEOUT_SECONDS = 10
MISSING_TABLE_CODES = {"42P01", "PGRST205"}

logger = logging.getLogger("uvicorn.error")


class PersonaOrm(PersonaRepositoryPort):

    def __init__(self):
        pass

    def is_configured(self) -> bool:
        return bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_ROLE_KEY"))

    @staticmethod
    def _base_url() -> str:
        url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        if not url or not os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
            raise HTTPException(503, "백엔드의 Supabase 환경 변수를 확인하세요.")
        return url

    @staticmethod
    def _headers(extra: dict[str, str] | None = None) -> dict[str, str]:
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        headers = {"apikey": key}
        if not key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {key}"
        if extra:
            headers.update(extra)
        return headers

    async def _request(self, method: str, **kwargs: Any) -> httpx.Response:
        url = f"{self._base_url()}/rest/v1/{REQUESTS_TABLE}"
        headers = self._headers(kwargs.pop("headers", None))
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                return await client.request(method, url, headers=headers, **kwargs)
        except httpx.RequestError as error:
            logger.warning("saju store request failed: %s", type(error).__name__)
            raise HTTPException(502, "Supabase 서버에 연결할 수 없습니다.") from None

    @staticmethod
    def _raise_for_status(result: httpx.Response, action: str) -> None:
        if result.is_success:
            return
        code = ""
        try:
            payload = result.json()
            if isinstance(payload, dict):
                code = str(payload.get("code") or "")
        except ValueError:
            pass
        # 원시 오류 응답은 프론트로 내려주지 않고 상태 코드와 오류 코드만 기록합니다.
        logger.warning("saju store %s error: status=%s code=%s", action, result.status_code, code)
        if code in MISSING_TABLE_CODES:
            raise HTTPException(503, "사주 요청 테이블이 준비되지 않았습니다. 마이그레이션 SQL 을 실행해 주세요.")
        raise HTTPException(502, "사주 요청 데이터를 처리하지 못했습니다.")

    async def insert_request(self, requested_at: str) -> str:
        result = await self._request(
            "POST",
            json={"requested_at": requested_at, "status": "processing"},
            headers={"Prefer": "return=representation"},
        )
        self._raise_for_status(result, "insert request")
        return str(result.json()[0]["id"])

    async def update_request(self, request_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
        result = await self._request(
            "PATCH",
            params={"id": f"eq.{request_id}", "select": REQUEST_COLUMNS},
            json=fields,
            headers={"Prefer": "return=representation"},
        )
        self._raise_for_status(result, "update request")
        rows = result.json()
        return rows[0] if rows else None

    async def list_requests(self, status: str | None, limit: int) -> list[dict[str, Any]]:
        params = {"select": REQUEST_COLUMNS, "order": "requested_at.desc", "limit": str(limit)}
        if status:
            params["status"] = f"eq.{status}"
        result = await self._request("GET", params=params)
        self._raise_for_status(result, "list requests")
        return result.json()

    async def count_requests(self, status: str | None = None) -> int:
        params = {"select": "id", "limit": "1"}
        if status:
            params["status"] = f"eq.{status}"
        result = await self._request("GET", params=params, headers={"Prefer": "count=exact"})
        self._raise_for_status(result, "count requests")
        # Content-Range: 0-0/12  또는  */0
        total = result.headers.get("content-range", "").rsplit("/", 1)[-1]
        return int(total) if total.isdigit() else 0
