from uuid import UUID

from fastapi import APIRouter, Query

from ..model.saju_model import (
    SajuRequestItem,
    SajuRequestList,
    SajuRequestStatus,
    SajuRequestStatusUpdate,
)
from ..service.saju_request_service import SajuRequestService

# 만수도령 사주 요청 관리(관리자 전용). 관리자 권한 검증은 Hub 등록 시(backend/hub/spoke_registry.py, 접근 등급 admin) Facade 의 require_admin 의존성으로 겁니다.
# Router 는 요청 수신, Pydantic 입력 검증, Service 호출, 응답 반환만 합니다.
router = APIRouter(prefix="/admin/saju", tags=["saju-admin"], include_in_schema=False)


@router.get("/requests")
async def list_requests(status: SajuRequestStatus | None = Query(default=None)) -> SajuRequestList:
    return await SajuRequestService().list_requests(status)


@router.post("/requests/{request_id}/status")
async def update_status(request_id: UUID, data: SajuRequestStatusUpdate) -> SajuRequestItem:
    return await SajuRequestService().update_status(str(request_id), data.status)
