from ..model.allocation_request import AllocationPlan
from .allocation_strategy import AllocationStrategy


class WeightedStrategy(AllocationStrategy):
    """Weighted Allocation: 가중합 치안 수요 점수(40/30/20/10)에 비례해 나눕니다(최소·최대 조건 적용)."""

    name = "weighted"

    def __init__(self):
        pass

    def allocate(self, plan: AllocationPlan) -> list[int]:
        return self.bounded_apportion(plan, [0.0] * len(plan.districts), plan.demand_scores)
