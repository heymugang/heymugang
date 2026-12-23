from dataclasses import dataclass

from ..constants.allocation_constants import DEFAULT_PLAN_YEAR, StrategyName


# AllocationBuilder 가 만드는 배분 조건(불변). 튜플은 모두 districts 순서와 같습니다.
@dataclass(frozen=True)
class AllocationPlan:
    districts: tuple[str, ...]
    demand_scores: tuple[float, ...]
    demand_ranks: tuple[int, ...]
    crime_counts: tuple[int, ...]
    cctv_counts: tuple[int, ...]
    total_units: int
    min_units: int
    max_units: int
    strategy: StrategyName
    plan_year: int = DEFAULT_PLAN_YEAR
