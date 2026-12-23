from dataclasses import replace

import pandas as pd
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from backend.spokes.workspace.seoul.domain.builders.allocation_builder import AllocationBuilder
from backend.spokes.workspace.seoul.domain.policies.condition_handler import AllocationConditionError
from backend.spokes.workspace.seoul.use_cases.dtos.allocation_request import AllocationRequest
from backend.spokes.workspace.seoul.domain.constants.district_constants import DISTRICTS
from backend.spokes.workspace.seoul.domain.vos.demand_weights import DemandWeights
from backend.spokes.workspace.seoul.use_cases.services.allocation_service import STRATEGIES, AllocationService
from backend.spokes.workspace.seoul.use_cases.services.analysis_service import AnalysisService
from backend.spokes.workspace.seoul.use_cases.services.cctv_service import CctvService
from backend.spokes.workspace.seoul.use_cases.services.preprocess_service import PreprocessService

TOTAL, LOW, HIGH = 1000, 10, 150
STRATEGY_NAMES = ["equal", "proportional", "weighted", "greedy", "integer_programming", "genetic"]


def make_plan(strategy: str = "integer_programming", total: int = TOTAL, low: int = LOW, high: int = HIGH):
    dataset = PreprocessService().load_dataset()
    scored = AnalysisService().scored_districts(dataset, DemandWeights())
    return (
        AllocationBuilder().districts(scored).total_units(total).bounds(low, high).strategy(strategy).build()
    )


# 06. 최적화: 6개 알고리즘이 모두 총합·최소·최대·정수 조건을 지키는지, 정수계획법이 목적함수 최적인지 검증합니다.
class TestAllocation:
    @classmethod
    def setup_class(cls):
        cls.plan = make_plan()
        cls.service = AllocationService()
        cls.results = {name: cls.service.run(replace(cls.plan, strategy=name)) for name in STRATEGY_NAMES}

    def units(self, name: str) -> list[int]:
        return [item.allocated_count for item in self.results[name].allocations]

    def test_registry_has_six_strategies(self):
        assert sorted(STRATEGIES) == sorted(STRATEGY_NAMES)
        assert "genetic" in STRATEGIES

    @pytest.mark.parametrize("name", STRATEGY_NAMES)
    def test_constraints(self, name):
        units = self.units(name)
        assert len(units) == 25
        assert all(type(value) is int for value in units)
        assert sum(units) == TOTAL
        assert min(units) >= LOW and max(units) <= HIGH
        result = self.results[name]
        assert result.is_valid and all(check.passed for check in result.checks if check.required)

    def test_equal_gives_40_each(self):
        assert set(self.units("equal")) == {40}

    def test_integer_programming_is_optimal(self):
        best = self.results["integer_programming"].objective_value
        for name in STRATEGY_NAMES:
            assert best >= self.results[name].objective_value - 1e-6

    def test_integer_programming_matches_greedy_for_linear_objective(self):
        assert self.units("integer_programming") == self.units("greedy")
        units = sorted(self.units("integer_programming"), reverse=True)
        # 최소 250대(25×10) 후 남은 750대 = 140×5 + 50 → 상위 5개 구 150대, 6위 60대, 나머지 10대
        assert units[:6] == [150] * 5 + [60] and set(units[6:]) == {10}

    def test_top_demand_district_gets_max(self):
        top = min(self.results["integer_programming"].allocations, key=lambda item: item.demand_rank)
        assert top.district == "송파구" and top.allocated_count == HIGH

    def test_weighted_follows_demand_order(self):
        demand_order = next(c for c in self.results["weighted"].checks if c.name == "demand_order")
        assert demand_order.passed

    def test_proportional_follows_crime_count(self):
        pairs = sorted(zip(self.plan.crime_counts, self.units("proportional")))
        assert all(left[1] <= right[1] for left, right in zip(pairs, pairs[1:]))

    def test_genetic_reproducible(self):
        result = self.service.run(replace(self.plan, strategy="genetic"))
        assert result == self.results["genetic"]
        assert result.objective_value >= self.results["weighted"].objective_value

    def test_after_count(self):
        for item in self.results["integer_programming"].allocations:
            assert item.cctv_count_after == item.cctv_count + item.allocated_count

    def test_compare_sorted_by_objective(self):
        comparisons = self.service.compare(self.plan)
        values = [item.objective_value for item in comparisons]
        assert len(comparisons) == 6 and values == sorted(values, reverse=True)

    @pytest.mark.parametrize("name", STRATEGY_NAMES)
    def test_other_conditions(self, name):
        # 경계 조건: 최소 = 최대(전부 40대), 총합이 최솟값 합과 같은 경우(전부 10대)
        for total, low, high, expected in ((1000, 40, 40, {40}), (250, 10, 150, {10})):
            plan = replace(self.plan, strategy=name, total_units=total, min_units=low, max_units=high)
            units = [item.allocated_count for item in self.service.run(plan).allocations]
            assert set(units) == expected and sum(units) == total


class TestValidationChain:
    def test_chain_reports_violations(self):
        plan = make_plan()
        bad = [5] + [160] + [40] * 23  # 최소·최대·총합 위반
        checks = {check.name: check for check in AllocationService.validation_chain().handle(plan, bad)}
        assert not checks["min_units"].passed
        assert not checks["max_units"].passed
        assert not checks["total_units"].passed
        assert checks["integer"].passed and checks["district_count"].passed

    def test_chain_rejects_non_integer(self):
        plan = make_plan()
        checks = AllocationService.validation_chain().handle(plan, [40.5] + [40] * 24)
        assert not next(check for check in checks if check.name == "integer").passed


class TestBuilderAndRequest:
    def test_builder_requires_all_conditions(self):
        with pytest.raises(ValueError):
            AllocationBuilder().total_units(TOTAL).build()

    def test_condition_handler_rejects_infeasible(self):
        # Builder 는 조건을 구성만 하고, 실현 가능성은 ConditionHandler(Handler 패턴)가 검증합니다.
        service = AllocationService()
        for total, low, high, failed in ((200, LOW, HIGH, "total_lower_bound"), (4000, LOW, HIGH, "total_upper_bound"),
                                         (1000, 50, 40, "min_max_order")):
            plan = make_plan(total=total, low=low, high=high)
            checks = {check.name: check for check in AllocationService.condition_chain().handle(plan, [])}
            assert not checks[failed].passed
            with pytest.raises(AllocationConditionError):
                service.check_conditions(plan)
            with pytest.raises(AllocationConditionError):
                service.run(plan)  # 전략 실행 전에 항상 조건을 검증

    def test_condition_handler_passes_default(self):
        checks = AllocationService().check_conditions(make_plan())
        assert [check.name for check in checks] == ["plan_year", "min_max_order", "total_lower_bound", "total_upper_bound"]
        assert all(check.passed for check in checks)

    def test_builder_requires_25_districts(self):
        frame = pd.DataFrame({
            "district": ["강남구"], "demand_score": [1.0], "rank": [1], "crime_count": [1], "cctv_count": [1],
        })
        with pytest.raises(ValueError):
            AllocationBuilder().districts(frame).total_units(TOTAL).bounds(LOW, HIGH).strategy("equal").build()

    def test_request_defaults(self):
        request = AllocationRequest()
        assert request.plan_year == 2027
        assert (request.total_units, request.min_units, request.max_units) == (1000, 10, 150)
        assert request.strategy == "integer_programming"
        assert (request.weights.crime_rate, request.weights.cctv_shortage) == (0.4, 0.3)

    def test_request_validation(self):
        # Pydantic 은 자료형·범위만 검증(422), 조건 간 관계는 Handler 가 검증(400)
        for bad in ({"strategy": "unknown"}, {"plan_year": 2025}, {"plan_year": 2036}, {"total_units": 0}, {"max_units": 0}):
            with pytest.raises(ValidationError):
                AllocationRequest(**bad)
        for infeasible in ({"min_units": 200, "max_units": 150}, {"total_units": 100}):
            with pytest.raises(HTTPException) as caught:
                CctvService().allocate(AllocationRequest(**infeasible))
            assert caught.value.status_code == 400 and "배분 조건을 확인해 주세요" in caught.value.detail


class TestFacade:
    def test_allocate_default_request(self):
        result = CctvService().allocate(AllocationRequest())
        assert result.result.strategy == "integer_programming"
        assert result.result.total_allocated == TOTAL
        assert [item.strategy for item in result.comparisons][0] in {"integer_programming", "greedy"}
        assert [item.district for item in result.result.allocations] == list(DISTRICTS)
        assert any("생활인구" in text for text in result.limitations)
