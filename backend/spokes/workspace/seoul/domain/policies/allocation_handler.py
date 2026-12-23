from abc import ABC, abstractmethod

from ..vos.allocation_plan import AllocationPlan
from ...use_cases.dtos.allocation_result import ValidationCheck


class AllocationHandler(ABC):
    """Chain of Responsibility: 배분 결과 검증 체인의 한 고리.

    각 핸들러는 자기 검증만 하고 결과를 쌓은 뒤 다음 핸들러로 넘깁니다.
    모든 검증 결과를 보고하기 위해 실패해도 체인을 끊지 않으며, 실패 판단은 AllocationService 가 합니다.
    """

    def __init__(self):
        self._next: AllocationHandler | None = None

    def set_next(self, handler: "AllocationHandler") -> "AllocationHandler":
        """다음 핸들러를 연결하고 그 핸들러를 돌려줘 a.set_next(b).set_next(c) 로 이을 수 있게 합니다."""
        self._next = handler
        return handler

    def handle(self, plan: AllocationPlan, allocation: list[int]) -> list[ValidationCheck]:
        checks = self.check(plan, allocation)
        if self._next is not None:
            checks += self._next.handle(plan, allocation)
        return checks

    @abstractmethod
    def check(self, plan: AllocationPlan, allocation: list[int]) -> list[ValidationCheck]:
        """이 핸들러가 맡은 검증 결과를 돌려줍니다."""
