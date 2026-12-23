from itertools import combinations

from ..vos.allocation_plan import AllocationPlan
from ...use_cases.dtos.allocation_result import ValidationCheck
from .allocation_handler import AllocationHandler


class FairnessHandler(AllocationHandler):
    """수요 점수 순서 역전(점수가 더 높은 구가 더 적게 받은 쌍)을 셉니다.

    참고 지표(required=False)입니다. 단일 지표(범죄 건수) 기준인 Proportional 은 역전이 생길 수 있습니다.
    """

    def __init__(self):
        super().__init__()

    def check(self, plan: AllocationPlan, allocation: list[int]) -> list[ValidationCheck]:
        inversions = sum(
            1
            for left, right in combinations(range(min(len(allocation), len(plan.districts))), 2)
            if (plan.demand_scores[left] - plan.demand_scores[right])
            * (allocation[left] - allocation[right]) < 0
        )
        return [
            ValidationCheck(
                name="demand_order", passed=inversions == 0, required=False,
                detail=f"수요 점수 순서 역전 {inversions}쌍",
            ),
        ]
