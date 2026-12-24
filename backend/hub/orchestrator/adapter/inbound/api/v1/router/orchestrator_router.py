from fastapi import APIRouter

from ..schema.orchestrator_schema import OrchestratorTaskRequest, TaskAssignment
from ......app.use_cases.orchestrator_interactor import OrchestratorInteractor

# Manager 에이전트 오케스트레이터 입구(inbound adapter). spoke_registry 에 접근 등급 owner(OWNER 전용)로 등록합니다.
router = APIRouter(prefix="/orchestrator", tags=["orchestrator"], include_in_schema=False)


@router.post("/tasks")
def assign_task(data: OrchestratorTaskRequest) -> TaskAssignment:
    return OrchestratorInteractor().assign(data.task)
