from datetime import date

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
