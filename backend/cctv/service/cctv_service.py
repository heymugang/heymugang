import logging
from collections.abc import Callable
from typing import NamedTuple, TypeVar

import pandas as pd
from fastapi import HTTPException

from ..builder.allocation_builder import AllocationBuilder
from ..handler.cctv_data_handler import DISTRICT_GEOJSON_SOURCE
from ..model.allocation_request import AllocationPlan, AllocationRequest
from ..model.allocation_result import AllocationMap, AllocationResult
from ..model.cctv_model import CctvSummary, DistrictData
from ..model.metric_model import CctvMetrics, DemandWeights
from .allocation_service import AllocationService
from .analysis_service import AnalysisService
from .map_service import DistrictMapRow, MapService
from .preprocess_service import CctvDataset, PreprocessService

logger = logging.getLogger("uvicorn.error")
T = TypeVar("T")


class PreparedAllocation(NamedTuple):
    dataset: CctvDataset
    scored: pd.DataFrame  # 지표·수요 점수가 붙은 자치구 25행
    plan: AllocationPlan
    analysis: AnalysisService


class CctvService:
    """Facade: Router 가 부르는 단일 진입점.

    전처리(PreprocessService) → 지표 분석(AnalysisService) → 배분 조건 구성(AllocationBuilder)
    → 알고리즘 실행·검증(AllocationService) 흐름을 조율하고 응답 모델만 돌려줍니다.
    """

    def __init__(self):
        pass

    def read_summary(self) -> CctvSummary:
        def run() -> CctvSummary:
            dataset = PreprocessService().load_dataset()
            districts = [DistrictData(**row) for row in dataset.districts.to_dict("records")]
            return CctvSummary(
                district_count=len(districts),
                cctv_total=sum(item.cctv_count for item in districts),
                crime_total=sum(item.crime_count for item in districts),
                population_total=sum(item.population for item in districts),
                sources=dataset.sources,
                districts=districts,
            )

        return self._guard(run)

    def read_metrics(self, weights: DemandWeights | None = None) -> CctvMetrics:
        return self._guard(
            lambda: AnalysisService().read_metrics(PreprocessService().load_dataset(), weights or DemandWeights()),
        )

    @staticmethod
    def _prepare(request: AllocationRequest) -> PreparedAllocation:
        """전처리 → 수요 점수 → 배분 조건(Builder) 까지 배분·지도가 함께 쓰는 단계."""
        analysis = AnalysisService()
        dataset = PreprocessService().load_dataset()
        scored = analysis.scored_districts(dataset, request.weights)
        plan = (
            AllocationBuilder()
            .districts(scored)
            .total_units(request.total_units)
            .bounds(request.min_units, request.max_units)
            .strategy(request.strategy)
            .build()
        )
        return PreparedAllocation(dataset, scored, plan, analysis)

    def render_map(self, request: AllocationRequest) -> AllocationMap:
        def run() -> AllocationMap:
            prepared = self._prepare(request)
            result = AllocationService().run(prepared.plan)  # 검증 체인을 통과한 배분만 지도에 그립니다.
            source = prepared.scored.set_index("district")
            rows: list[DistrictMapRow] = [
                {
                    "district": item.district,
                    "population": int(source.at[item.district, "population"]),
                    "crime_count": int(source.at[item.district, "crime_count"]),
                    "cctv_count": item.cctv_count,
                    "demand_score": item.demand_score,
                    "demand_rank": item.demand_rank,
                    "allocated_count": item.allocated_count,
                }
                for item in result.allocations
            ]
            return AllocationMap(
                strategy=result.strategy,
                total_allocated=result.total_allocated,
                district_count=len(rows),
                max_allocated=result.max_allocated,
                boundary_source=DISTRICT_GEOJSON_SOURCE,
                html=MapService().render(rows, result.strategy, prepared.plan.max_units),
            )

        return self._guard(run)

    def allocate(self, request: AllocationRequest) -> AllocationResult:
        def run() -> AllocationResult:
            dataset, _, plan, analysis = self._prepare(request)
            allocation = AllocationService()
            return AllocationResult(
                total_units=plan.total_units,
                min_units=plan.min_units,
                max_units=plan.max_units,
                weights=request.weights,
                result=allocation.run(plan),
                comparisons=allocation.compare(plan),
                limitations=[
                    "목적함수(Σ 수요 점수 × 배분 대수)가 선형이라 정수계획법 최적해는 수요 점수가 높은 구부터 "
                    "최대 대수를 채우는 형태가 되며, 같은 목적함수를 쓰는 Greedy 와 결과가 같습니다.",
                    "Proportional 은 2025년 범죄 발생 건수, Weighted 는 치안 수요 점수에 비례한 배분입니다.",
                    "기존 설치 대수는 수요 점수의 CCTV 부족도로만 반영되며, 배분 후 재계산은 하지 않습니다.",
                    *analysis.limitations(analysis.crime_type_metrics(dataset.crime_by_type)),
                ],
            )

        return self._guard(run)

    @staticmethod
    def _guard(action: Callable[[], T]) -> T:
        """데이터 검증·배분 제약 위반(ValueError)은 상세를 서버 로그에만 남기고 500 으로 응답합니다."""
        try:
            return action()
        except ValueError as error:
            logger.error("cctv processing failed: %s", error)
            raise HTTPException(500, "CCTV 데이터 처리에 실패했습니다.") from None
