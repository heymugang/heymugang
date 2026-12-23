from ..vos.allocation_plan import AllocationPlan
from ...use_cases.dtos.allocation_result import ValidationCheck
from .allocation_handler import AllocationHandler


class BudgetHandler(AllocationHandler):
    """배분 총합이 추가 CCTV 총 대수(예산)와 정확히 같은지 검증합니다. 필수 제약조건입니다."""

    def __init__(self):
        super().__init__()

    def check(self, plan: AllocationPlan, allocation: list[int]) -> list[ValidationCheck]:
        total = sum(allocation)
        return [
            ValidationCheck(
                name="total_units", passed=total == plan.total_units, required=True,
                detail=f"총합 {total}대 (조건 {plan.total_units}대)",
            ),
        ]
