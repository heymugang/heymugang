from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


# GET /saju/lunar-calendar 응답 스키마: 필드명이 frontend/components/saju-form.tsx 의 LunarCalendarInfo 와 같아야 합니다.
class LunarCalendarInfo(BaseModel):
    solar_date: date
    lunar_year: int
    lunar_month: int
    lunar_day: int
    is_leap_month: bool
    year_ganji: str
    month_ganji: str
    day_ganji: str
    weekday: str


# 사주 요청 처리 상태: DB 컬럼 saju_requests.status 의 check 제약과 같아야 합니다.
SajuRequestStatus = Literal["processing", "completed", "failed"]


# /admin/saju 응답·요청 스키마: 필드명이 frontend/lib/saju-admin-types.ts 의 타입, DB 컬럼(saju_requests)과 같아야 합니다.
# 개인 정보(이름·생년월일·태어난 시간·성별)와 사주 결과는 저장·반환하지 않습니다.
class SajuRequestItem(BaseModel):
    id: str
    requested_at: datetime
    status: SajuRequestStatus
    completed_at: datetime | None


class SajuRequestSummary(BaseModel):
    total_count: int
    processing_count: int
    completed_count: int
    failed_count: int


class SajuRequestList(BaseModel):
    items: list[SajuRequestItem]
    summary: SajuRequestSummary


class SajuRequestStatusUpdate(BaseModel):
    status: SajuRequestStatus
