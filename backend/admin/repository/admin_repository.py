import logging
import os
from typing import Any

import httpx
from fastapi import HTTPException

# 관리자 통계·활동 로그 데이터 접근. RLS 가 켜진 테이블과 service_role 전용 함수를 백엔드만 호출합니다.
# 마이그레이션: backend/supabase_admin.sql(daily_visits), backend/migrations/20261221_activity_logs.sql(activity_logs)
ACTIVITY_TABLE = "activity_logs"
TIMEOUT_SECONDS = 10
RECORD_TIMEOUT_SECONDS = 3
MISSING_OBJECT_CODES = {"42P01", "PGRST202", "PGRST205"}

logger = logging.getLogger("uvicorn.error")


class AdminRepository:
    """Data access: Supabase REST·RPC·Auth Admin API 를 호출하고 원본 응답을 돌려줍니다. 가공은 Service 에서 합니다."""

    def __init__(self):
        pass

    @staticmethod
    def _base_url() -> str:
        url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        if not url or not os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
            raise HTTPException(503, "백엔드의 SUPABASE_SERVICE_ROLE_KEY 환경 변수를 확인하세요.")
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

    async def _request(self, method: str, path: str, *, timeout: float = TIMEOUT_SECONDS, **kwargs: Any) -> httpx.Response:
        url = f"{self._base_url()}/{path.lstrip('/')}"
        headers = self._headers(kwargs.pop("headers", None))
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                return await client.request(method, url, headers=headers, **kwargs)
        except httpx.RequestError as error:
            logger.warning("admin repository request failed: %s", type(error).__name__)
            raise HTTPException(502, "Supabase 서버에 연결할 수 없습니다.") from None

    @staticmethod
    def _error_code(result: httpx.Response) -> str:
        try:
            payload = result.json()
            return str(payload.get("code") or "") if isinstance(payload, dict) else ""
        except ValueError:
            return ""

    def _raise_for_status(self, result: httpx.Response, action: str, message: str) -> None:
        if result.is_success:
            return
        code = self._error_code(result)
        # 원시 오류 응답은 프론트로 내려주지 않고 상태 코드와 오류 코드만 기록합니다.
        logger.warning("admin repository %s error: status=%s code=%s", action, result.status_code, code)
        if code in MISSING_OBJECT_CODES:
            raise HTTPException(503, "활동 이력 테이블이 준비되지 않았습니다. 마이그레이션 SQL 을 실행해 주세요.")
        raise HTTPException(502, message)

    # ---------- 기존 통계(daily_visits, 전체 회원 수) ----------

    async def find_daily_visit_count(self, visit_date: str) -> int:
        result = await self._request(
            "GET", "rest/v1/daily_visits", params={"visit_date": f"eq.{visit_date}", "select": "visit_count"}
        )
        if not result.is_success:
            if result.status_code in (401, 403) or self._error_code(result) == "42501":
                raise HTTPException(
                    502,
                    "daily_visits 테이블의 service_role 조회 권한이 없습니다. "
                    "Supabase SQL Editor에서 'GRANT SELECT, INSERT, UPDATE ON TABLE public.daily_visits TO service_role;'을 실행해 주세요.",
                )
            raise HTTPException(502, "오늘 방문자 수 조회에 실패했습니다. Supabase daily_visits 테이블을 확인하세요.")
        rows = result.json()
        return int(rows[0]["visit_count"]) if rows else 0

    async def count_members(self) -> int:
        result = await self._request("GET", "auth/v1/admin/users", params={"page": 1, "per_page": 1})
        if not result.is_success:
            raise HTTPException(502, "전체 회원 수 조회에 실패했습니다.")
        payload = result.json()
        total = payload.get("total")
        if total is None:
            header_total = result.headers.get("x-total-count")
            total = int(header_total) if header_total and header_total.isdigit() else len(payload.get("users") or [])
        return int(total)

    # ---------- 활동 로그 ----------

    async def find_daily_summary(self, visit_date: str) -> dict[str, Any]:
        result = await self._request(
            "POST", "rest/v1/rpc/activity_daily_summary", json={"target_date": visit_date}
        )
        self._raise_for_status(result, "daily summary", "활동 통계를 불러오지 못했습니다.")
        payload = result.json()
        return payload if isinstance(payload, dict) else {}

    async def find_activity_page(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        result = await self._request("POST", "rest/v1/rpc/activity_log_page", json=params)
        self._raise_for_status(result, "activity page", "활동 이력을 불러오지 못했습니다.")
        rows = result.json()
        return rows if isinstance(rows, list) else []

    async def insert_activity_rows(self, rows: list[dict[str, Any]]) -> None:
        """중복 방지 키(dedupe_key)가 같은 행은 무시하고 저장합니다."""
        result = await self._request(
            "POST",
            f"rest/v1/{ACTIVITY_TABLE}",
            params={"on_conflict": "dedupe_key"},
            json=rows,
            headers={"Prefer": "resolution=ignore-duplicates,return=minimal"},
            timeout=RECORD_TIMEOUT_SECONDS,
        )
        self._raise_for_status(result, "insert activity", "활동 이력을 저장하지 못했습니다.")
