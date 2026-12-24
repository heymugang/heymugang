from abc import ABC, abstractmethod
from typing import Any


# 사주 요청 현황 저장소 계약(saju_requests 테이블). 구현은 adapter/outbound/orm/persona_orm.py
class PersonaRepositoryPort(ABC):

    def __init__(self):
        pass

    @abstractmethod
    def is_configured(self) -> bool:
        """저장소 접속 정보가 설정되어 있는지"""

    @abstractmethod
    async def insert_request(self, requested_at: str) -> str:
        """처리 중 상태로 요청을 기록하고 요청 ID 를 돌려줍니다."""

    @abstractmethod
    async def update_request(self, request_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
        """요청 상태·완료 시간을 바꾸고 바뀐 행을 돌려줍니다(없으면 None)."""

    @abstractmethod
    async def list_requests(self, status: str | None, limit: int) -> list[dict[str, Any]]:
        """최근 요청 목록"""

    @abstractmethod
    async def count_requests(self, status: str | None = None) -> int:
        """요청 개수(상태별)"""
