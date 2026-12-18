from ..model.allocation_request import AllocationPlan
from .allocation_strategy import AllocationStrategy


class EqualStrategy(AllocationStrategy):
    """Equal Allocation: 수요와 관계없이 모든 구에 같은 대수를 나눕니다(1,000 ÷ 25 = 40대). 비교 기준선입니다."""

    name = "equal"

    def __init__(self):
        pass

    def allocate(self, plan: AllocationPlan) -> list[int]:
        count = len(plan.districts)
        return self.bounded_apportion(plan, [0.0] * count, [1.0] * count)
