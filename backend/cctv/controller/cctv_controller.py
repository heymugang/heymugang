from fastapi import APIRouter

from ..model.cctv_model import CctvRequest, CctvResult, CctvSummary
from ..service.cctv_service import CctvService

# Router 는 요청 수신, Pydantic 입력 검증, Service 호출, 응답 반환만 합니다.
router = APIRouter(prefix="/cctv", tags=["cctv"])


@router.get("")
def read_summary() -> CctvSummary:
    return CctvService().read_summary()


@router.post("")
def create(data: CctvRequest) -> CctvResult:
    return CctvService().create(data)
