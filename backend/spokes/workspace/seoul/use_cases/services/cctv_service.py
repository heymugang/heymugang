import logging
from collections.abc import Callable
from typing import NamedTuple, TypeVar

import pandas as pd
from fastapi import HTTPException

from ...domain.builders.allocation_builder import AllocationBuilder
from ...adapter.outbound.repository.cctv_data_handler import DISTRICT_GEOJSON_SOURCE
from ...domain.policies.condition_handler import AllocationConditionError
from ..dtos.allocation_request import AllocationRequest
from ...domain.vos.allocation_plan import AllocationPlan
from ..dtos.allocation_result import (
    AllocationMap, AllocationResult, AllocationSimulation, StrategyResult, ValidationCheck,
)
from ..dtos.cctv_model import CctvSummary, DistrictData
from ...domain.entities.seoul_model import SeoulModel
from ..dtos.metric_model import CctvMetrics
from ...domain.vos.demand_weights import DemandWeights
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
    conditions: list[ValidationCheck]  # 입력 조건 검증 결과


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
        """전처리 → 수요 점수 → 배분 조건 구성(Builder) → 입력 조건 검증(Handler) 까지 배분·지도가 함께 쓰는 단계."""
        analysis = AnalysisService()
        dataset = PreprocessService().load_dataset()
        scored = analysis.scored_districts(dataset, request.weights)
        plan = (
            AllocationBuilder()
            .plan_year(request.plan_year)
            .seoul_districts([SeoulModel(**row) for row in dataset.districts.to_dict("records")], scored)
            .total_units(request.total_units)
            .bounds(request.min_units, request.max_units)
            .strategy(request.strategy)
            .build()
        )
        conditions = AllocationService().check_conditions(plan)
        return PreparedAllocation(dataset, scored, plan, analysis, conditions)

    @staticmethod
    def _allocation_result(prepared: PreparedAllocation, request: AllocationRequest) -> AllocationResult:
        """선택한 전략 실행(Strategy) + 결과 검증(Handler) + 5개 알고리즘 비교."""
        dataset, _, plan, analysis, conditions = prepared
        allocation = AllocationService()
        return AllocationResult(
            plan_year=plan.plan_year,
            district_count=len(plan.districts),
            total_units=plan.total_units,
            min_units=plan.min_units,
            max_units=plan.max_units,
            weights=request.weights,
            condition_checks=conditions,
            result=allocation.run(plan),
            comparisons=allocation.compare(plan),
            limitations=[
                f"배분 연도({plan.plan_year}년)는 설치 계획 연도입니다. 수요 점수는 CCTV 2026년 6월, 범죄·인구 2025년 "
                "실측 데이터로 계산하며 미래 범죄·인구 예측값이 아닙니다.",
                "목적함수(Σ 수요 점수 × 배분 대수)가 선형이라 정수계획법 최적해는 수요 점수가 높은 구부터 "
                "최대 대수를 채우는 형태가 되며, 같은 목적함수를 쓰는 Greedy 와 결과가 같습니다.",
                "Proportional 은 2025년 범죄 발생 건수, Weighted 는 치안 수요 점수에 비례한 배분입니다.",
                "기존 설치 대수는 수요 점수의 CCTV 부족도로만 반영되며, 배분 후 재계산은 하지 않습니다.",
                *analysis.limitations(analysis.crime_type_metrics(dataset.crime_by_type)),
            ],
        )

    @staticmethod
    def _allocation_map(prepared: PreparedAllocation, result: StrategyResult) -> AllocationMap:
        """검증 체인을 통과한 배분 결과로 Folium 단계구분도를 그립니다."""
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
        plan = prepared.plan
        return AllocationMap(
            plan_year=plan.plan_year,
            strategy=result.strategy,
            total_allocated=result.total_allocated,
            district_count=len(rows),
            max_allocated=result.max_allocated,
            boundary_source=DISTRICT_GEOJSON_SOURCE,
            html=MapService().render(rows, result.strategy, plan.max_units, plan.plan_year),
        )

    def render_map(self, request: AllocationRequest) -> AllocationMap:
        def run() -> AllocationMap:
            prepared = self._prepare(request)
            return self._allocation_map(prepared, AllocationService().run(prepared.plan))

        return self._guard(run)

    def allocate(self, request: AllocationRequest) -> AllocationResult:
        return self._guard(lambda: self._allocation_result(self._prepare(request), request))

    def simulate(self, request: AllocationRequest) -> AllocationSimulation:
        """09 지도 시뮬레이션: 한 번 구성·검증한 조건으로 배분 결과와 지도를 함께 만듭니다."""
        def run() -> AllocationSimulation:
            prepared = self._prepare(request)
            allocation = self._allocation_result(prepared, request)
            return AllocationSimulation(allocation=allocation, map=self._allocation_map(prepared, allocation.result))

        return self._guard(run)

    @staticmethod
    def _guard(action: Callable[[], T]) -> T:
        """입력 조건 위반은 400 과 안내 문구로, 데이터 검증·배분 제약 위반은 상세를 서버 로그에만 남기고 500 으로 응답합니다."""
        try:
            return action()
        except AllocationConditionError as error:
            raise HTTPException(400, str(error)) from None
        except ValueError as error:
            logger.error("cctv processing failed: %s", error)
            raise HTTPException(500, "CCTV 데이터 처리에 실패했습니다.") from None
