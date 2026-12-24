from datetime import date
from uuid import UUID

from fastapi import APIRouter, Query

from ......adapter.outbound.mappers.persona_mapper import PersonaMapper
from ......adapter.outbound.orm.persona_orm import PersonaOrm
from ......use_cases.interactors.persona_interactor import PersonaInteractor
from ..schema.persona_schema import (
    LunarCalendarInfo,
    SajuRequestItem,
    SajuRequestList,
    SajuRequestStatus,
    SajuRequestStatusUpdate,
)

# 사주 API(이전 backend/persona 의 saju_controller + saju_admin_controller). 주소와 요청·응답 형식은 그대로입니다.
# Router 는 요청 수신, Pydantic 입력 검증, 유스케이스 호출, 응답 반환만 합니다.
router = APIRouter(prefix="/saju", tags=["saju"])

# 만수도령 사주 요청 관리(OWNER 전용). 권한 검증은 Hub 등록 시(backend/hub/spoke_registry.py, 접근 등급 owner) Facade 의 require_owner 의존성으로 겁니다.
admin_router = APIRouter(prefix="/admin/saju", tags=["saju-admin"], include_in_schema=False)


def _interactor() -> PersonaInteractor:
    return PersonaInteractor(repository=PersonaOrm(), lunar_calendar=PersonaMapper())


@router.get("/lunar-calendar")
async def read_lunar_calendar(
    birth_date: date = Query(description="양력 생년월일 (YYYY-MM-DD)"),
) -> LunarCalendarInfo:
    return await _interactor().read_lunar_calendar(birth_date)


@admin_router.get("/requests")
async def list_requests(status: SajuRequestStatus | None = Query(default=None)) -> SajuRequestList:
    return await _interactor().list_requests(status)


@admin_router.post("/requests/{request_id}/status")
async def update_status(request_id: UUID, data: SajuRequestStatusUpdate) -> SajuRequestItem:
    return await _interactor().update_status(str(request_id), data.status)
