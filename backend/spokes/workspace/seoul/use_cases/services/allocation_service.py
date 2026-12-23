from dataclasses import replace

from ...domain.policies.allocation_handler import AllocationHandler
from ...domain.policies.budget_handler import BudgetHandler
from ...domain.policies.condition_handler import AllocationConditionError, ConditionHandler
from ...domain.policies.constraint_handler import ConstraintHandler
from ...domain.policies.fairness_handler import FairnessHandler
from ...domain.vos.allocation_plan import AllocationPlan
from ...domain.constants.allocation_constants import StrategyName
from ..dtos.allocation_result import DistrictAllocation, StrategyResult, ValidationCheck
from ...domain.strategies.allocation_strategy import AllocationStrategy
from ...domain.strategies.equal_strategy import EqualStrategy
from ...domain.strategies.greedy_strategy import GreedyStrategy
from ...domain.strategies.genetic_strategy import GeneticStrategy
from ...domain.strategies.integer_programming_strategy import IntegerProgrammingStrategy
from ...domain.strategies.proportional_strategy import ProportionalStrategy
from ...domain.strategies.weighted_strategy import WeightedStrategy

DECIMALS = 6

# 전략 등록표: 새 알고리즘은 여기에 클래스만 추가합니다(이름으로 분기하는 코드 없음).
STRATEGIES: dict[StrategyName, type[AllocationStrategy]] = {
    strategy.name: strategy
    for strategy in (
        EqualStrategy, ProportionalStrategy, WeightedStrategy, GreedyStrategy, IntegerProgrammingStrategy, GeneticStrategy,
    )
}


class AllocationService:
    """Use case(Strategy Context): plan 의 알고리즘을 실행하고 검증 체인(Chain of Responsibility)을 통과시킵니다."""

    def __init__(self):
        pass

    @staticmethod
    def validation_chain() -> AllocationHandler:
        """제약조건(25개 구·정수·최소·최대) → 예산(총합) → 공정성(참고) 순서의 검증 체인."""
        chain = ConstraintHandler()
        chain.set_next(BudgetHandler()).set_next(FairnessHandler())
        return chain

    @staticmethod
    def condition_chain() -> AllocationHandler:
        """배분 전 입력 조건 검증 체인(계획 연도·최소 ≤ 최대·총 대수 범위)."""
        return ConditionHandler()

    def check_conditions(self, plan: AllocationPlan) -> list[ValidationCheck]:
        """입력 조건을 검증해 결과를 돌려주고, 하나라도 어기면 AllocationConditionError 로 실패합니다."""
        checks = self.condition_chain().handle(plan, [])
        failed = [check.detail for check in checks if check.required and not check.passed]
        if failed:
            raise AllocationConditionError("배분 조건을 확인해 주세요: " + " / ".join(failed))
        return checks

    def run(self, plan: AllocationPlan) -> StrategyResult:
        """요청한 알고리즘을 실행합니다. 입력 조건 또는 필수 제약조건을 어기면 결과를 내보내지 않고 실패합니다."""
        self.check_conditions(plan)  # 전략은 실현 가능한 조건을 전제로 하므로 항상 먼저 검증합니다.
        allocation = STRATEGIES[plan.strategy]().allocate(plan)
        checks = self.validation_chain().handle(plan, allocation)
        failed = [check.name for check in checks if check.required and not check.passed]
        if failed:
            raise ValueError(f"allocation({plan.strategy}): 제약조건 위반 {failed}")

        return StrategyResult(
            strategy=plan.strategy,
            objective_value=round(sum(s * x for s, x in zip(plan.demand_scores, allocation)), DECIMALS),
            total_allocated=sum(allocation),
            min_allocated=min(allocation),
            max_allocated=max(allocation),
            is_valid=True,
            checks=checks,
            allocations=[
                DistrictAllocation(
                    district=district,
                    demand_score=round(score, DECIMALS),
                    demand_rank=rank,
                    cctv_count=cctv,
                    allocated_count=units,
                    cctv_count_after=cctv + units,
                )
                for district, score, rank, cctv, units in zip(
                    plan.districts, plan.demand_scores, plan.demand_ranks, plan.cctv_counts, allocation,
                )
            ],
        )

    def compare(self, plan: AllocationPlan) -> list[StrategyResult]:
        """등록된 모든 알고리즘을 같은 조건으로 실행해 목적함수 내림차순으로 돌려줍니다."""
        results = [self.run(replace(plan, strategy=name)) for name in STRATEGIES]
        return sorted(results, key=lambda result: result.objective_value, reverse=True)
