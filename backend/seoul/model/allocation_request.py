from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from .metric_model import DemandWeights

# 배분 알고리즘 이름: strategy 의 name 과 같아야 합니다.
StrategyName = Literal["equal", "proportional", "weighted", "greedy", "integer_programming", "genetic"]

# 배분 연도는 '설치 계획 연도' 라벨입니다. 분석 데이터(CCTV 2026.6, 범죄·인구 2025)는 바뀌지 않으며 미래 예측이 아닙니다.
DEFAULT_PLAN_YEAR = 2027
MIN_PLAN_YEAR = 2026
MAX_PLAN_YEAR = 2035


# POST /cctv, /cctv/map, /cctv/simulation 요청 스키마.
# 기본값은 설계안(2027년 계획, 1,000대, 구별 10~150대, 정수계획법, 가중치 40/30/20/10)입니다.
# 여기서는 자료형·범위만 확인하고, 조건 간 관계(최소 ≤ 최대, 총 대수 실현 가능성)는 ConditionHandler 가 검증합니다.
class AllocationRequest(BaseModel):
    plan_year: int = Field(default=DEFAULT_PLAN_YEAR, ge=MIN_PLAN_YEAR, le=MAX_PLAN_YEAR)
    total_units: int = Field(default=1000, ge=1, le=100_000)
    min_units: int = Field(default=10, ge=0, le=100_000)
    max_units: int = Field(default=150, ge=1, le=100_000)
    strategy: StrategyName = "integer_programming"
    weights: DemandWeights = Field(default_factory=DemandWeights)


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
