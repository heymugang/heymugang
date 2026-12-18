from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .district_model import DISTRICTS
from .metric_model import DemandWeights

# 배분 알고리즘 이름: strategy 의 name 과 같아야 합니다.
StrategyName = Literal["equal", "proportional", "weighted", "greedy", "integer_programming"]


# POST /cctv 요청 스키마. 기본값이 06 설계안(1,000대, 구별 10~150대, 정수계획법, 가중치 40/30/20/10)입니다.
class AllocationRequest(BaseModel):
    total_units: int = Field(default=1000, ge=1, le=100_000)
    min_units: int = Field(default=10, ge=0)
    max_units: int = Field(default=150, ge=1)
    strategy: StrategyName = "integer_programming"
    weights: DemandWeights = Field(default_factory=DemandWeights)

    @model_validator(mode="after")
    def check_feasible(self) -> "AllocationRequest":
        count = len(DISTRICTS)
        if self.min_units > self.max_units:
            raise ValueError("최소 대수는 최대 대수보다 클 수 없습니다.")
        if not count * self.min_units <= self.total_units <= count * self.max_units:
            raise ValueError(
                f"총 대수는 {count}개 구 × 최소 대수 이상, × 최대 대수 이하여야 합니다.",
            )
        return self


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
