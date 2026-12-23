from ..vos.allocation_plan import AllocationPlan
from ..constants.allocation_constants import MAX_PLAN_YEAR, MIN_PLAN_YEAR
from ...use_cases.dtos.allocation_result import ValidationCheck
from .allocation_handler import AllocationHandler


class AllocationConditionError(ValueError):
    """입력 조건이 실현 불가능할 때 쓰는 예외. Facade 가 400 과 안내 문구로 바꿉니다."""


class ConditionHandler(AllocationHandler):
    """배분 전에 입력 조건을 검증합니다: 계획 연도 범위, 최소 ≤ 최대, 총 대수가 25개 구 × 최소~최대 범위 안인지.

    배분 결과 검증 체인과 같은 Chain of Responsibility 기반이며, 배분 전이므로 allocation 은 쓰지 않습니다.
    """

    def __init__(self):
        super().__init__()

    def check(self, plan: AllocationPlan, allocation: list[int]) -> list[ValidationCheck]:
        count = len(plan.districts)
        lower, upper = count * plan.min_units, count * plan.max_units
        order_ok = plan.min_units <= plan.max_units
        return [
            ValidationCheck(
                name="plan_year", passed=MIN_PLAN_YEAR <= plan.plan_year <= MAX_PLAN_YEAR, required=True,
                detail=f"배분 연도 {plan.plan_year}년 (계획 연도 {MIN_PLAN_YEAR}~{MAX_PLAN_YEAR}년)",
            ),
            ValidationCheck(
                name="min_max_order", passed=order_ok, required=True,
                detail=f"자치구별 최소 {plan.min_units}대 ≤ 최대 {plan.max_units}대",
            ),
            ValidationCheck(
                name="total_lower_bound", passed=plan.total_units >= lower, required=True,
                detail=f"신규 설치 목표 {plan.total_units:,}대 ≥ {count}개 구 × 최소 {plan.min_units}대 = {lower:,}대",
            ),
            ValidationCheck(
                name="total_upper_bound", passed=plan.total_units <= upper, required=True,
                detail=f"신규 설치 목표 {plan.total_units:,}대 ≤ {count}개 구 × 최대 {plan.max_units}대 = {upper:,}대",
            ),
        ]
