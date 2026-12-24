from pydantic import BaseModel, ConfigDict, Field

# 응답 모델은 유스케이스 계층(app/ports/input)에 있고, adapter 가 쓰도록 다시 내보냅니다. 의존 방향: adapter → app
from ......app.ports.input.orchestrator_use_case import TaskAssignment

__all__ = ["OrchestratorTaskRequest", "TaskAssignment"]


class OrchestratorTaskRequest(BaseModel):
    # 앞뒤 공백을 지운 뒤 검사하므로 공백만 보낸 작업도 빈 입력(422)으로 거절됩니다.
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    task: str = Field(min_length=1, max_length=1000)
