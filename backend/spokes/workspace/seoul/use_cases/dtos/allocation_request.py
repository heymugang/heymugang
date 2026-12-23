from pydantic import BaseModel, Field

from ...domain.vos.demand_weights import DemandWeights
from ...domain.constants.allocation_constants import DEFAULT_PLAN_YEAR, MAX_PLAN_YEAR, MIN_PLAN_YEAR, StrategyName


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
