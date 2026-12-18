import math
from typing import Self

import pandas as pd

from ..model.allocation_request import AllocationPlan, StrategyName
from ..model.district_model import DISTRICTS

DISTRICT_COLUMNS = ["district", "demand_score", "rank", "crime_count", "cctv_count"]


class AllocationBuilder:
    """Builder: 배분 조건(자치구 수요 점수, 총 대수, 구별 최소·최대, 알고리즘)을 단계별로 받아 AllocationPlan 을 만듭니다."""

    def __init__(self):
        self._districts: pd.DataFrame | None = None
        self._total_units: int | None = None
        self._bounds: tuple[int, int] | None = None
        self._strategy: StrategyName | None = None

    def districts(self, scored: pd.DataFrame) -> Self:
        """AnalysisService.score 결과(district, demand_score, rank, crime_count, cctv_count)를 받습니다."""
        self._districts = scored[DISTRICT_COLUMNS]
        return self

    def total_units(self, total: int) -> Self:
        self._total_units = total
        return self

    def bounds(self, min_units: int, max_units: int) -> Self:
        self._bounds = (min_units, max_units)
        return self

    def strategy(self, name: StrategyName) -> Self:
        self._strategy = name
        return self

    def build(self) -> AllocationPlan:
        if self._districts is None or self._total_units is None or self._bounds is None or self._strategy is None:
            raise ValueError("builder: 자치구·총 대수·최소/최대·알고리즘을 모두 지정해야 합니다.")
        min_units, max_units = self._bounds
        frame = self._districts.set_index("district").reindex(DISTRICTS)
        if frame.isna().any().any():
            raise ValueError("builder: 25개 자치구의 수요 점수가 모두 있어야 합니다.")
        scores = [float(value) for value in frame["demand_score"]]
        if any(not math.isfinite(value) or value < 0 for value in scores):
            raise ValueError("builder: 수요 점수는 0 이상의 유한한 값이어야 합니다.")
        count = len(DISTRICTS)
        if min_units > max_units or not count * min_units <= self._total_units <= count * max_units:
            raise ValueError("builder: 총 대수와 구별 최소·최대 조건을 동시에 만족할 수 없습니다.")

        return AllocationPlan(
            districts=DISTRICTS,
            demand_scores=tuple(scores),
            demand_ranks=tuple(int(value) for value in frame["rank"]),
            crime_counts=tuple(int(value) for value in frame["crime_count"]),
            cctv_counts=tuple(int(value) for value in frame["cctv_count"]),
            total_units=self._total_units,
            min_units=min_units,
            max_units=max_units,
            strategy=self._strategy,
        )
