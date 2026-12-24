from collections.abc import Mapping, Sequence
from typing import Any

from fastapi import APIRouter

from .spoke_registry import AccessLevel, UsageService, SpokeRegistry


class HubRouter:
    """Hub: 등록된 Spoke 라우터를 접근 등급별 보안 의존성과 함께 하나의 라우터로 묶습니다.

    - 보안 의존성은 Facade 가 넘겨줍니다(Hub 는 Facade 를 import 하지 않아 Main → Facade → Hub → Spoke 한 방향을 지킵니다).
    - 업무 로직·DB 접근은 하지 않습니다. 예외로 hub/orchestrator(Manager 에이전트)만 유스케이스를 둡니다(CLAUDE.md 1.1).
    """

    def __init__(
        self,
        access_dependencies: Mapping[AccessLevel, Sequence[Any]],
        registry: SpokeRegistry | None = None,
    ):
        self.access_dependencies = access_dependencies
        self.registry = registry or SpokeRegistry()

    def build(self) -> APIRouter:
        hub = APIRouter()
        for entry in self.registry.entries():
            hub.include_router(entry.router, dependencies=list(self.access_dependencies[entry.access]))
        return hub

    def activities(self) -> dict[tuple[str, str], UsageService]:
        """Facade 활동 기록이 '서비스 이용'으로 기록할 Spoke API 목록"""
        return self.registry.activities()
