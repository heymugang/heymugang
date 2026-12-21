from fastapi import APIRouter

from ..model.allocation_request import AllocationRequest
from ..model.allocation_result import AllocationMap, AllocationResult, AllocationSimulation
from ..model.cctv_model import CctvSummary
from ..model.metric_model import CctvMetrics, DemandWeights
from ..service.cctv_service import CctvService

# Router 는 요청 수신, Pydantic 입력 검증, Service(Facade) 호출, 응답 반환만 합니다.
router = APIRouter(prefix="/cctv", tags=["cctv"])


@router.get("")
def read_summary() -> CctvSummary:
    return CctvService().read_summary()


@router.get("/metrics")
def read_metrics() -> CctvMetrics:
    return CctvService().read_metrics()


@router.post("/metrics")
def update_metrics(weights: DemandWeights) -> CctvMetrics:
    return CctvService().read_metrics(weights)


@router.post("")
def allocate(data: AllocationRequest) -> AllocationResult:
    return CctvService().allocate(data)


@router.post("/map")
def render_map(data: AllocationRequest) -> AllocationMap:
    return CctvService().render_map(data)


@router.post("/simulation")
def simulate(data: AllocationRequest) -> AllocationSimulation:
    return CctvService().simulate(data)


from .geocoding_controller import router as geocoding_router
router.include_router(geocoding_router)


@router.get("/district-boundaries")
def district_boundaries():
    from ..handler.cctv_data_handler import CctvDataHandler
    return CctvDataHandler().read_district_geojson()
