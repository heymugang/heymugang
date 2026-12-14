from datetime import date

from fastapi import APIRouter, Query

from ..model.saju_model import LunarCalendarInfo
from ..service.saju_service import SajuService

router = APIRouter(prefix="/saju", tags=["saju"])


@router.get("/lunar-calendar")
async def read_lunar_calendar(
    birth_date: date = Query(description="양력 생년월일 (YYYY-MM-DD)"),
) -> LunarCalendarInfo:
    return await SajuService().read_lunar_calendar(birth_date)
