import logging
import os
from typing import Any

import httpx
from fastapi import HTTPException

from ...config.facade_config import refresh_env

# 접속 기록 데이터 접근: daily_visits 집계 함수(increment_daily_visit)와 activity_logs 쓰기.
# RLS 가 켜진 테이블·함수를 service_role 키를 가진 백엔드만 호출합니다.
ACTIVITY_TABLE = "activity_logs"
TIMEOUT_SECONDS = 10
RECORD_TIMEOUT_SECONDS = 3
MISSING_OBJECT_CODES = {"42P01", "PGRST202", "PGRST205"}

logger = logging.getLogger("uvicorn.error")


class ActivityRepository:
    """Data access: Supabase REST·RPC 호출만 합니다. 분류·중복 방지 키 계산은 Service 에서 합니다."""

    def __init__(self):
        pass

    @staticmethod
    def _service_headers(key: str, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {"apikey": key}
        if not key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {key}"
        if extra:
            headers.update(extra)
        return headers

    async def increment_daily_visit(self, visit_date: str) -> bool:
        """오늘 방문자 수를 1 늘립니다(backend/main.py 의 /visit 집계를 그대로 옮김). 설정이 없거나 실패하면 False."""
        refresh_env()
        url = os.getenv("SUPABASE_URL")
        service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        if not url or not service_key:
            return False
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                result = await client.post(
                    f"{url.rstrip('/')}/rest/v1/rpc/increment_daily_visit",
                    headers=self._service_headers(service_key),
                    json={"target_date": visit_date},
                )
        except httpx.RequestError:
            return False
        return result.is_success

    async def insert_activity_rows(self, rows: list[dict[str, Any]]) -> None:
        """중복 방지 키(dedupe_key)가 같은 행은 무시하고 저장합니다."""
        url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        if not url or not service_key:
            raise HTTPException(503, "백엔드의 SUPABASE_SERVICE_ROLE_KEY 환경 변수를 확인하세요.")
        try:
            async with httpx.AsyncClient(timeout=RECORD_TIMEOUT_SECONDS) as client:
                result = await client.post(
                    f"{url}/rest/v1/{ACTIVITY_TABLE}",
                    params={"on_conflict": "dedupe_key"},
                    json=rows,
                    headers=self._service_headers(
                        service_key, {"Prefer": "resolution=ignore-duplicates,return=minimal"}
                    ),
                )
        except httpx.RequestError as error:
            logger.warning("activity insert failed: %s", type(error).__name__)
            raise HTTPException(502, "Supabase 서버에 연결할 수 없습니다.") from None
        if result.is_success:
            return
        code = ""
        try:
            payload = result.json()
            code = str(payload.get("code") or "") if isinstance(payload, dict) else ""
        except ValueError:
            pass
        # 원시 오류 응답은 프론트로 내려주지 않고 상태 코드와 오류 코드만 기록합니다.
        logger.warning("activity insert error: status=%s code=%s", result.status_code, code)
        if code in MISSING_OBJECT_CODES:
            raise HTTPException(503, "활동 이력 테이블이 준비되지 않았습니다. 마이그레이션 SQL 을 실행해 주세요.")
        raise HTTPException(502, "활동 이력을 저장하지 못했습니다.")
