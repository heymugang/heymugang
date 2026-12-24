from abc import ABC, abstractmethod

from pydantic import BaseModel


class TaskAssignment(BaseModel):
    """작업 배분 결과. agent_id 는 프론트엔드 라운지 에이전트 id(frontend/lib/office-agents.ts)와 같습니다."""

    agent_id: str
    agent_name: str
    reason: str
    matched_keywords: list[str]


# 오케스트레이터 입력 포트: adapter 가 호출할 유스케이스 계약입니다.
class OrchestratorUseCase(ABC):

    def __init__(self):
        pass

    @abstractmethod
    def assign(self, task: str) -> TaskAssignment:
        """작업 내용을 받아 담당 에이전트를 고릅니다."""
