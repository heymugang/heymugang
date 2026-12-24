from abc import ABC, abstractmethod
from datetime import date

from ...domain.constants.persona_constants import SajuRequestStatus
from ..dtos.persona_dto import LunarCalendarInfo, SajuRequestItem, SajuRequestList


# 사주 유스케이스 입력 포트: router(adapter)가 호출하는 계약입니다.
class PersonaInputPort(ABC):

    def __init__(self):
        pass

    @abstractmethod
    async def read_lunar_calendar(self, birth_date: date) -> LunarCalendarInfo:
        """양력 생년월일의 음력·간지 정보를 조회하고 요청 현황을 기록합니다."""

    @abstractmethod
    async def list_requests(self, status: SajuRequestStatus | None) -> SajuRequestList:
        """관리자: 사주 요청 목록과 상태별 개수"""

    @abstractmethod
    async def update_status(self, request_id: str, status: SajuRequestStatus) -> SajuRequestItem:
        """관리자: 사주 요청 처리 상태 변경"""
