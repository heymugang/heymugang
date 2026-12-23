from datetime import date

from fastapi import APIRouter, Query, Request

from ..model.admin_model import ActivityLogList, ActivitySort, ActorType, AdminStats, ServiceName
from ..service.admin_service import AdminService

# 관리자 대시보드 통계(router: OWNER·ADMIN)와 접속 및 활동 이력(owner_router: OWNER 전용).
# 권한 검증은 Hub 등록 시(backend/hub/spoke_registry.py, 접근 등급 admin·owner) Facade 의 require_admin·require_owner 의존성으로 겁니다(두 의존성이 request.state.admin_email 을 채웁니다).
# Router 는 요청 수신, Pydantic 입력 검증, Service 호출, 응답 반환만 합니다.
router = APIRouter(prefix="/admin", tags=["admin"], include_in_schema=False)
owner_router = APIRouter(prefix="/admin", tags=["admin"], include_in_schema=False)


@router.get("/stats")
async def read_stats(request: Request) -> AdminStats:
    return await AdminService().read_stats(request.state.admin_email)


@owner_router.get("/activity-logs")
async def read_activity_logs(
    target_date: date | None = Query(default=None, alias="date"),
    actor_type: ActorType | None = Query(default=None),
    service: ServiceName | None = Query(default=None),
    sort: ActivitySort = Query(default="newest"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0, le=100_000),
) -> ActivityLogList:
    return await AdminService().read_activity_logs(
        target_date=target_date,
        actor_type=actor_type,
        service=service,
        sort=sort,
        limit=limit,
        offset=offset,
    )
