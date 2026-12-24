import asyncio
import logging
from datetime import date, datetime, timezone
from typing import Any

from fastapi import HTTPException

from ...domain.constants.persona_constants import DEFAULT_LIST_LIMIT, SajuRequestStatus
from ..dtos.persona_dto import LunarCalendarInfo, SajuRequestItem, SajuRequestList, SajuRequestSummary
from ..ports.persona_input_port import PersonaInputPort
from ..ports.persona_output_port import PersonaOutputPort
from ..ports.persona_repository_port import PersonaRepositoryPort

logger = logging.getLogger("uvicorn.error")


# 사주 유스케이스 구현(이전 backend/persona 의 SajuService + SajuRequestService).
# 사주한입 요청 현황은 요청 ID, 요청 시간, 처리 상태, 완료 시간만 다루고 생년월일·결과는 저장하지 않습니다.
class PersonaInteractor(PersonaInputPort):

    def __init__(self, repository: PersonaRepositoryPort, lunar_calendar: PersonaOutputPort):
        self.repository = repository
        self.lunar_calendar = lunar_calendar

    # ---------- 사주한입: 음력 조회 + 요청 기록 ----------

    async def read_lunar_calendar(self, birth_date: date) -> LunarCalendarInfo:
        request_id = await self.start_request()
        try:
            info = await self.lunar_calendar.fetch_lunar_calendar(birth_date)
        except Exception:
            await self.finish_request(request_id, succeeded=False)
            raise
        await self.finish_request(request_id, succeeded=True)
        return info

    # ---------- 사주한입 요청 기록(실패해도 사주 서비스는 계속 동작) ----------

    async def start_request(self) -> str | None:
        if not self.repository.is_configured():
            return None
        try:
            # 요청 시간과 완료 시간을 같은 시계(백엔드)로 기록해 완료 시간이 요청 시간보다 앞서지 않게 합니다.
            return await self.repository.insert_request(self._now())
        except HTTPException as error:
            logger.warning("saju request record skipped: %s", error.detail)
            return None

    async def finish_request(self, request_id: str | None, succeeded: bool) -> None:
        if not request_id:
            return
        try:
            await self.repository.update_request(request_id, self._status_fields("completed" if succeeded else "failed"))
        except HTTPException as error:
            logger.warning("saju request status update skipped: %s", error.detail)

    # ---------- 관리자 조회·상태 변경 ----------

    async def list_requests(self, status: SajuRequestStatus | None) -> SajuRequestList:
        rows, total, processing, completed, failed = await asyncio.gather(
            self.repository.list_requests(status, DEFAULT_LIST_LIMIT),
            self.repository.count_requests(),
            self.repository.count_requests("processing"),
            self.repository.count_requests("completed"),
            self.repository.count_requests("failed"),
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
        row = await self.repository.update_request(request_id, self._status_fields(status))
        if not row:
            raise HTTPException(404, "사주 요청을 찾을 수 없습니다.")
        return self._to_item(row)

    @staticmethod
    def _status_fields(status: SajuRequestStatus) -> dict[str, Any]:
        # 완료 시간은 '완료' 상태일 때만 기록하고, 다른 상태로 바꾸면 비웁니다.
        completed_at = PersonaInteractor._now() if status == "completed" else None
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
