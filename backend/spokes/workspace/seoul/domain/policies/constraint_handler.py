from ..vos.allocation_plan import AllocationPlan
from ...use_cases.dtos.allocation_result import ValidationCheck
from .allocation_handler import AllocationHandler


class ConstraintHandler(AllocationHandler):
    """자치구 수(25), 정수 여부, 구별 최소·최대 대수를 검증합니다. 모두 필수 제약조건입니다."""

    def __init__(self):
        super().__init__()

    def check(self, plan: AllocationPlan, allocation: list[int]) -> list[ValidationCheck]:
        count_ok = len(allocation) == len(plan.districts)
        integer_ok = all(isinstance(value, int) and not isinstance(value, bool) for value in allocation)
        low = min(allocation, default=0)
        high = max(allocation, default=0)
        return [
            ValidationCheck(
                name="district_count", passed=count_ok, required=True,
                detail=f"배분 {len(allocation)}개 / 자치구 {len(plan.districts)}개",
            ),
            ValidationCheck(
                name="integer", passed=integer_ok, required=True,
                detail="모든 배분 대수가 정수" if integer_ok else "정수가 아닌 배분 대수가 있음",
            ),
            ValidationCheck(
                name="min_units", passed=bool(allocation) and low >= plan.min_units, required=True,
                detail=f"최솟값 {low}대 (조건 {plan.min_units}대 이상)",
            ),
            ValidationCheck(
                name="max_units", passed=bool(allocation) and high <= plan.max_units, required=True,
                detail=f"최댓값 {high}대 (조건 {plan.max_units}대 이하)",
            ),
        ]
