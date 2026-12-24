import logging
import os
from datetime import date

import httpx
from fastapi import HTTPException

from ....use_cases.dtos.persona_dto import LunarCalendarInfo
from ....use_cases.ports.persona_output_port import PersonaOutputPort

KASI_LUNAR_URL = (
    "https://apis.data.go.kr/B090041/openapi/service/"
    "LrsrCldInfoService/getLunCalInfo"
)
logger = logging.getLogger("uvicorn.error")


# 외부 음양력 정보(KASI) 조회와 응답 매핑(이전 backend/persona 의 SajuService._fetch_lunar_calendar).
# KASI 원본 키를 응답 키(LunarCalendarInfo)로 바꿉니다.
class PersonaMapper(PersonaOutputPort):

    def __init__(self):
        pass

    async def fetch_lunar_calendar(self, birth_date: date) -> LunarCalendarInfo:
        api_key = os.getenv("KASI_API_KEY")
        if not api_key:
            raise HTTPException(503, "백엔드의 KASI_API_KEY 환경 변수를 확인하세요.")

        params = {
            "serviceKey": api_key,
            "solYear": f"{birth_date.year:04d}",
            "solMonth": f"{birth_date.month:02d}",
            "solDay": f"{birth_date.day:02d}",
            "_type": "json",
        }
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                result = await client.get(KASI_LUNAR_URL, params=params)
        except httpx.RequestError as error:
            # 요청 URL에 인증키가 포함되므로 예외 원문은 응답·로그에 남기지 않습니다.
            logger.warning("KASI request failed: %s", type(error).__name__)
            raise HTTPException(502, "음양력 정보 서버에 연결할 수 없습니다.") from None

        try:
            payload = result.json()["response"]
            header = payload["header"]
        except (ValueError, KeyError, TypeError):
            logger.warning("KASI unexpected response: status=%s", result.status_code)
            raise HTTPException(502, "음양력 정보를 조회하지 못했습니다.") from None

        if header.get("resultCode") != "00":
            logger.warning(
                "KASI error: code=%s msg=%s",
                header.get("resultCode"),
                header.get("resultMsg"),
            )
            raise HTTPException(502, "음양력 정보를 조회하지 못했습니다.")

        items = (payload.get("body") or {}).get("items") or {}
        item = items.get("item") if isinstance(items, dict) else None
        if isinstance(item, list):
            item = item[0] if item else None
        if not item:
            raise HTTPException(404, "해당 날짜의 음력 정보를 찾을 수 없습니다.")

        # KASI 원본 키 → 응답 키 매핑 (frontend/components/saju-form.tsx 의 LunarCalendarInfo 와 1:1)
        return LunarCalendarInfo(
            solar_date=birth_date,
            lunar_year=int(item["lunYear"]),
            lunar_month=int(item["lunMonth"]),
            lunar_day=int(item["lunDay"]),
            is_leap_month=item.get("lunLeapmonth") == "윤",
            year_ganji=item["lunSecha"],
            month_ganji=item["lunWolgeon"],
            day_ganji=item["lunIljin"],
            weekday=item["solWeek"],
        )
