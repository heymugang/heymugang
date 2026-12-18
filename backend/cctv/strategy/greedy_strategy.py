from ..model.allocation_request import AllocationPlan
from .allocation_strategy import AllocationStrategy


class GreedyStrategy(AllocationStrategy):
    """Greedy Algorithm: 모든 구에 최소 대수를 준 뒤, 남은 대수를 1대씩
    한계 이득(= 수요 점수)이 가장 큰 구에 최대 대수까지 줍니다. 점수가 같으면 자치구 순서를 따릅니다."""

    name = "greedy"

    def __init__(self):
        pass

    def allocate(self, plan: AllocationPlan) -> list[int]:
        units = [plan.min_units] * len(plan.districts)
        remaining = plan.total_units - sum(units)
        while remaining > 0:
            index = max(
                (index for index, value in enumerate(units) if value < plan.max_units),
                key=lambda index: plan.demand_scores[index],
            )
            units[index] += 1
            remaining -= 1
        return units
