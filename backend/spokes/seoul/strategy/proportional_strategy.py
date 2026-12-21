from ..model.allocation_request import AllocationPlan
from .allocation_strategy import AllocationStrategy


class ProportionalStrategy(AllocationStrategy):
    """Proportional Allocation: 단일 지표인 2025년 범죄 발생 건수에 비례해 나눕니다(최소·최대 조건 적용).

    복합 수요 점수를 쓰는 WeightedStrategy 와 비교하기 위한 단일 지표 기준선입니다.
    """

    name = "proportional"

    def __init__(self):
        pass

    def allocate(self, plan: AllocationPlan) -> list[int]:
        return self.bounded_apportion(plan, [0.0] * len(plan.districts), plan.crime_counts)
