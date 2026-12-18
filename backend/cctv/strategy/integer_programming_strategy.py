import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from ..model.allocation_request import AllocationPlan
from .allocation_strategy import AllocationStrategy


class IntegerProgrammingStrategy(AllocationStrategy):
    """Integer Programming(핵심 알고리즘): 혼합정수선형계획(scipy.optimize.milp, HiGHS)으로 풉니다.

    최대화  Σ 수요 점수_i × x_i
    제약    Σ x_i = 총 대수,  최소 ≤ x_i ≤ 최대,  x_i 는 정수
    """

    name = "integer_programming"

    def __init__(self):
        pass

    def allocate(self, plan: AllocationPlan) -> list[int]:
        count = len(plan.districts)
        result = milp(
            c=-np.asarray(plan.demand_scores, dtype=float),  # milp 는 최소화이므로 부호를 바꿉니다.
            constraints=LinearConstraint(np.ones((1, count)), plan.total_units, plan.total_units),
            integrality=np.ones(count),
            bounds=Bounds(plan.min_units, plan.max_units),
        )
        if not result.success or result.x is None:
            raise ValueError(f"integer_programming: 해를 찾지 못했습니다({result.message}).")
        return [int(round(value)) for value in result.x]
