from abc import ABC, abstractmethod
from datetime import date

from ..dtos.persona_dto import LunarCalendarInfo


# 사주 출력 포트: 외부 음양력 정보(KASI) 조회 계약입니다. 구현은 adapter/outbound/mappers/persona_mapper.py
class PersonaOutputPort(ABC):

    def __init__(self):
        pass

    @abstractmethod
    async def fetch_lunar_calendar(self, birth_date: date) -> LunarCalendarInfo:
        """양력 날짜의 음력·간지 정보를 외부 API 에서 받아 응답 형식으로 돌려줍니다."""
