import json
import re

import pytest
from fastapi import HTTPException

from backend.spokes.workspace.seoul.use_cases.dtos.allocation_request import AllocationRequest
from backend.spokes.workspace.seoul.domain.constants.district_constants import DISTRICTS
from backend.spokes.workspace.seoul.use_cases.services.cctv_service import CctvService


def map_counts(html: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for raw in re.findall(r'"properties": (\{[^{}]*\})', html):
        props = json.loads(raw)
        if "allocated_count" in props:
            counts[props["district"]] = props["allocated_count"]
    return counts


# 09 지도 시뮬레이션: Builder → Handler(조건) → Strategy → Handler(결과) → 지도, Facade 한 번 호출
class TestSimulation:
    @classmethod
    def setup_class(cls):
        cls.service = CctvService()
        cls.default = cls.service.simulate(AllocationRequest())

    def test_summary_fields(self):
        allocation = self.default.allocation
        assert allocation.plan_year == 2027 and self.default.map.plan_year == 2027
        assert allocation.district_count == 25 and self.default.map.district_count == 25
        assert allocation.total_units == 1000 and allocation.result.strategy == "integer_programming"
        assert all(check.passed for check in allocation.condition_checks)
        assert len(allocation.comparisons) == 6

    def test_map_matches_allocation(self):
        expected = {item.district: item.allocated_count for item in self.default.allocation.result.allocations}
        assert map_counts(self.default.map.html) == expected
        assert sum(expected.values()) == 1000

    def test_plan_year_is_label_only(self):
        other = self.service.simulate(AllocationRequest(plan_year=2030))
        assert other.allocation.plan_year == 2030
        same = [item.allocated_count for item in self.default.allocation.result.allocations]
        assert [item.allocated_count for item in other.allocation.result.allocations] == same  # 연도는 배분에 영향 없음
        assert any("실측 데이터" in text and "예측값이 아닙니다" in text for text in other.allocation.limitations)
        assert "2030" in other.map.html  # 범례 캡션의 계획 연도

    @pytest.mark.parametrize("strategy", ["equal", "proportional", "weighted", "greedy", "integer_programming", "genetic"])
    def test_custom_conditions(self, strategy):
        request = AllocationRequest(plan_year=2028, total_units=800, min_units=20, max_units=60, strategy=strategy)
        simulation = self.service.simulate(request)
        units = [item.allocated_count for item in simulation.allocation.result.allocations]
        assert sum(units) == 800 and min(units) >= 20 and max(units) <= 60 and len(units) == len(DISTRICTS)
        assert map_counts(simulation.map.html) == {
            item.district: item.allocated_count for item in simulation.allocation.result.allocations
        }

    def test_infeasible_conditions_return_400(self):
        for body in ({"total_units": 100}, {"total_units": 5000}, {"min_units": 80, "max_units": 40}):
            with pytest.raises(HTTPException) as caught:
                self.service.simulate(AllocationRequest(**body))
            assert caught.value.status_code == 400
