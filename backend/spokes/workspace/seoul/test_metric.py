import math

import pandas as pd
import pytest
from pydantic import ValidationError

from backend.spokes.workspace.seoul.domain.vos.demand_weights import DemandWeights
from backend.spokes.workspace.seoul.use_cases.services.analysis_service import AnalysisService, min_max, safe_divide
from backend.spokes.workspace.seoul.use_cases.services.cctv_service import CctvService


# 05. 자치구별 지표 비교: 정규화·역방향·가중합·분석용 데이터 검증
class TestMetricHelpers:
    def test_min_max_range(self):
        result = min_max(pd.Series([2.0, 4.0, 6.0]))
        assert result.tolist() == [0.0, 0.5, 1.0]

    def test_min_max_constant_is_zero(self):
        assert min_max(pd.Series([3.0, 3.0, 3.0])).tolist() == [0.0, 0.0, 0.0]

    def test_min_max_keeps_nan(self):
        result = min_max(pd.Series([1.0, float("nan"), 3.0]))
        assert result[0] == 0.0 and math.isnan(result[1]) and result[2] == 1.0

    def test_safe_divide_zero_denominator(self):
        result = safe_divide(pd.Series([5, 5]), pd.Series([0, 2]))
        assert math.isnan(result[0]) and result[1] == 2.5

    def test_score_handles_zero_denominator_and_constant(self):
        frame = pd.DataFrame({
            "district": ["A", "B", "C"],
            "population": [100, 100, 0],
            "cctv_count": [10, 10, 10],
            "crime_count": [10, 0, 5],
            "arrest_count": [5, 0, 5],
        })
        scored = AnalysisService.score(AnalysisService.indicators(frame), DemandWeights())
        assert scored["demand_score"].notna().all()
        assert scored["demand_score"].between(0, 1).all()
        c = scored.set_index("district").loc["C"]
        assert c["crime_rate_score"] == 0.0 and c["cctv_shortage_score"] == 0.0  # 인구 0 → 비율 없음 → 0점

    def test_weights_must_sum_to_one(self):
        with pytest.raises(ValidationError):
            DemandWeights(crime_rate=0.5, cctv_shortage=0.3, population=0.2, arrest_need=0.1)
        with pytest.raises(ValidationError):
            DemandWeights(crime_rate=-0.1, cctv_shortage=0.6, population=0.4, arrest_need=0.1)


class TestMetrics:
    @classmethod
    def setup_class(cls):
        cls.metrics = CctvService().read_metrics()
        cls.by_district = {item.district: item for item in cls.metrics.districts}

    def test_default_weights(self):
        weights = self.metrics.weights
        assert (weights.crime_rate, weights.cctv_shortage, weights.population, weights.arrest_need) == (0.4, 0.3, 0.2, 0.1)

    def test_scores_are_normalized(self):
        for name in ("crime_rate_score", "cctv_shortage_score", "population_score", "arrest_need_score"):
            values = [getattr(item, name) for item in self.metrics.districts]
            assert min(values) == pytest.approx(0) and max(values) == pytest.approx(1)

    def test_demand_score_is_weighted_sum(self):
        w = self.metrics.weights
        for item in self.metrics.districts:
            expected = (
                w.crime_rate * item.crime_rate_score + w.cctv_shortage * item.cctv_shortage_score
                + w.population * item.population_score + w.arrest_need * item.arrest_need_score
            )
            assert item.demand_score == pytest.approx(expected, abs=1e-5)

    def test_inverse_direction(self):
        # CCTV 밀도가 가장 높은 구는 부족도 0, 가장 낮은 구는 1
        densest = max(self.metrics.districts, key=lambda item: item.cctv_density or 0)
        sparsest = min(self.metrics.districts, key=lambda item: item.cctv_density or 0)
        assert densest.cctv_shortage_score == pytest.approx(0)
        assert sparsest.cctv_shortage_score == pytest.approx(1)
        best_arrest = max(self.metrics.districts, key=lambda item: item.arrest_rate or 0)
        assert best_arrest.arrest_need_score == pytest.approx(0)

    def test_indicator_formulas(self):
        gangnam = self.by_district["강남구"]
        assert gangnam.crime_rate == pytest.approx(5733 / 562508 * 100_000, abs=1e-5)
        assert gangnam.cctv_density == pytest.approx(7364 / 562508 * 1_000, abs=1e-5)
        assert gangnam.arrest_rate == pytest.approx(gangnam.arrest_count / gangnam.crime_count, abs=1e-5)

    def test_ranks_sorted(self):
        ranks = [item.rank for item in self.metrics.districts]
        scores = [item.demand_score for item in self.metrics.districts]
        assert ranks[0] == 1 and ranks == sorted(ranks)
        assert scores == sorted(scores, reverse=True)

    def test_heatmap_keeps_over_100_percent(self):
        cells = self.metrics.crime_types
        assert len(cells) == 125
        exceeded = [cell for cell in cells if cell.exceeds_occurrence]
        assert exceeded and all(cell.arrest_rate is not None and cell.arrest_rate > 1 for cell in exceeded)
        assert sum(cell.arrest_count for cell in cells) == 59721  # 보정 없이 원본 합계 유지
        assert any(str(len(exceeded)) in text for text in self.metrics.limitations)

    def test_correlation_matrix(self):
        cells = {(c.metric_x, c.metric_y): c.coefficient for c in self.metrics.correlations}
        assert len(cells) == 64
        assert cells[("crime_count", "crime_count")] == pytest.approx(1)
        assert cells[("population", "crime_rate")] == pytest.approx(cells[("crime_rate", "population")])

    def test_weights_are_configurable(self):
        population_only = DemandWeights(crime_rate=0, cctv_shortage=0, population=1, arrest_need=0)
        metrics = CctvService().read_metrics(population_only)
        assert metrics.districts[0].district == max(metrics.districts, key=lambda item: item.population).district
        assert metrics.districts[0].demand_score == pytest.approx(1)
