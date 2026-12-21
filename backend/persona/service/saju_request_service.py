import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException

from ..model.saju_model import (
    SajuRequestItem,
    SajuRequestList,
    SajuRequestStatus,
    SajuRequestSummary,
)
from .saju_store_service import SajuStoreService

DEFAULT_LIST_LIMIT = 100
logger = logging.getLogger("uvicorn.error")


class SajuRequestService:
    """사주한입 요청 현황 기록·관리. 요청 ID, 요청 시간, 처리 상태, 완료 시간만 다룹니다."""

    def __init__(self, store: SajuStoreService | None = None):
        self.store = store or SajuStoreService()

    # ---------- 사주한입 요청 기록(실패해도 사주 서비스는 계속 동작) ----------

    async def start_request(self) -> str | None:
        if not self.store.is_configured():
            return None
        try:
            # 요청 시간과 완료 시간을 같은 시계(백엔드)로 기록해 완료 시간이 요청 시간보다 앞서지 않게 합니다.
            return await self.store.insert_request(self._now())
        except HTTPException as error:
            logger.warning("saju request record skipped: %s", error.detail)
            return None

    async def finish_request(self, request_id: str | None, succeeded: bool) -> None:
        if not request_id:
            return
        try:
            await self.store.update_request(request_id, self._status_fields("completed" if succeeded else "failed"))
        except HTTPException as error:
            logger.warning("saju request status update skipped: %s", error.detail)

    # ---------- 관리자 조회·상태 변경 ----------

    async def list_requests(self, status: SajuRequestStatus | None) -> SajuRequestList:
        rows, total, processing, completed, failed = await asyncio.gather(
            self.store.list_requests(status, DEFAULT_LIST_LIMIT),
            self.store.count_requests(),
            self.store.count_requests("processing"),
            self.store.count_requests("completed"),
            self.store.count_requests("failed"),
        )
        return SajuRequestList(
            items=[self._to_item(row) for row in rows],
            summary=SajuRequestSummary(
                total_count=total,
                processing_count=processing,
                completed_count=completed,
                failed_count=failed,
            ),
        )

    async def update_status(self, request_id: str, status: SajuRequestStatus) -> SajuRequestItem:
        row = await self.store.update_request(request_id, self._status_fields(status))
        if not row:
            raise HTTPException(404, "사주 요청을 찾을 수 없습니다.")
        return self._to_item(row)

    @staticmethod
    def _status_fields(status: SajuRequestStatus) -> dict[str, Any]:
        # 완료 시간은 '완료' 상태일 때만 기록하고, 다른 상태로 바꾸면 비웁니다.
        completed_at = SajuRequestService._now() if status == "completed" else None
        return {"status": status, "completed_at": completed_at}

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _to_item(row: dict[str, Any]) -> SajuRequestItem:
        return SajuRequestItem(
            id=str(row["id"]),
            requested_at=row["requested_at"],
            status=row["status"],
            completed_at=row.get("completed_at"),
        )
