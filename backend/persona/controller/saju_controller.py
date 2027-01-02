from datetime import date

from fastapi import APIRouter, Query, Response

from ..model.saju_chart_model import SajuChartRequest, SajuChartResponse
from ..model.saju_model import LunarCalendarInfo
from ..service.saju_chart_service import SajuChartService
from ..service.saju_service import SajuService

router = APIRouter(prefix="/saju", tags=["saju"])


@router.get("/lunar-calendar")
async def read_lunar_calendar(
    birth_date: date = Query(description="양력 생년월일 (YYYY-MM-DD)"),
) -> LunarCalendarInfo:
    return await SajuService().read_lunar_calendar(birth_date)


@router.post("/chart")
async def create_chart(request: SajuChartRequest, response: Response) -> SajuChartResponse:
    # 출생 정보가 담긴 응답이라 브라우저·프록시에 캐시하지 않습니다.
    response.headers["Cache-Control"] = "no-store"
    return await SajuChartService().create_chart(request)
