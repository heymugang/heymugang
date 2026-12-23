import numpy as np
import pandas as pd

from ...adapter.outbound.repository.cctv_data_handler import SOURCES
from ..dtos.metric_model import CctvMetrics, CrimeTypeMetric, DistrictMetric, MetricCorrelation
from ...domain.vos.demand_weights import DemandWeights
from .preprocess_service import CctvDataset

CRIME_RATE_UNIT = 100_000  # 인구 10만 명당
CCTV_DENSITY_UNIT = 1_000  # 인구 1천 명당
CORRELATION_METRICS = [
    "population", "cctv_count", "crime_count", "arrest_count",
    "crime_rate", "cctv_density", "arrest_rate", "demand_score",
]
DECIMALS = 6


def safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    """분모가 0이면 NaN(정의되지 않음)을 돌려줍니다."""
    return numerator.astype(float).div(denominator.where(denominator != 0))


def min_max(values: pd.Series) -> pd.Series:
    """0~1 Min-Max 정규화. NaN 은 NaN 으로 두고, 최댓값 = 최솟값이면 모두 0 으로 둡니다."""
    low, high = values.min(), values.max()
    if pd.isna(low) or high == low:
        return pd.Series(np.where(values.isna(), np.nan, 0.0), index=values.index)
    return (values - low) / (high - low)


def _optional(value: float) -> float | None:
    return None if pd.isna(value) else round(float(value), DECIMALS)


class AnalysisService:
    """Use case: 자치구별 지표 계산, Min-Max 정규화, 가중합 수요 점수와 분석용(산점도·상관·히트맵) 데이터 조립."""

    def __init__(self):
        pass

    def scored_districts(self, dataset: CctvDataset, weights: DemandWeights) -> pd.DataFrame:
        """자치구 25행에 지표·지표 점수·demand_score·rank 를 붙여 rank 순으로 돌려줍니다."""
        return self.score(self.indicators(dataset.districts), weights)

    def read_metrics(self, dataset: CctvDataset, weights: DemandWeights) -> CctvMetrics:
        districts = self.scored_districts(dataset, weights)
        crime_types = self.crime_type_metrics(dataset.crime_by_type)
        return CctvMetrics(
            weights=weights,
            districts=[
                DistrictMetric(**{
                    key: _optional(value) if isinstance(value, float) else value
                    for key, value in row.items()
                })
                for row in districts[list(DistrictMetric.model_fields)].to_dict("records")
            ],
            crime_types=crime_types,
            correlations=self.correlations(districts),
            limitations=self.limitations(crime_types),
        )

    @staticmethod
    def indicators(districts: pd.DataFrame) -> pd.DataFrame:
        frame = districts.copy()
        frame["crime_rate"] = safe_divide(frame["crime_count"], frame["population"]) * CRIME_RATE_UNIT
        frame["cctv_density"] = safe_divide(frame["cctv_count"], frame["population"]) * CCTV_DENSITY_UNIT
        # 검거 > 발생이어도 원본 비율을 그대로 씁니다.
        frame["arrest_rate"] = safe_divide(frame["arrest_count"], frame["crime_count"])
        return frame

    @staticmethod
    def score(frame: pd.DataFrame, weights: DemandWeights) -> pd.DataFrame:
        """정규화 → 역방향(CCTV 밀도·검거율) → 가중합. 계산할 수 없는(NaN) 지표 점수는 0(수요 근거 없음)으로 둡니다."""
        frame = frame.copy()
        frame["crime_rate_score"] = min_max(frame["crime_rate"]).fillna(0.0)
        frame["cctv_shortage_score"] = (1 - min_max(frame["cctv_density"])).fillna(0.0)
        frame["population_score"] = min_max(frame["population"].astype(float)).fillna(0.0)
        frame["arrest_need_score"] = (1 - min_max(frame["arrest_rate"])).fillna(0.0)
        frame["demand_score"] = (
            weights.crime_rate * frame["crime_rate_score"]
            + weights.cctv_shortage * frame["cctv_shortage_score"]
            + weights.population * frame["population_score"]
            + weights.arrest_need * frame["arrest_need_score"]
        )
        frame["rank"] = frame["demand_score"].round(DECIMALS).rank(method="min", ascending=False).astype(int)
        return frame.sort_values(["rank", "district"]).reset_index(drop=True)

    @staticmethod
    def crime_type_metrics(by_type: pd.DataFrame) -> list[CrimeTypeMetric]:
        rates = safe_divide(by_type["arrest_count"], by_type["occurrence_count"])
        return [
            CrimeTypeMetric(
                district=row.district,
                crime_type=row.crime_type,
                occurrence_count=int(row.occurrence_count),
                arrest_count=int(row.arrest_count),
                arrest_rate=_optional(rate),
                exceeds_occurrence=bool(row.arrest_count > row.occurrence_count),
            )
            for row, rate in zip(by_type.itertuples(index=False), rates)
        ]

    @staticmethod
    def correlations(frame: pd.DataFrame) -> list[MetricCorrelation]:
        matrix = frame[CORRELATION_METRICS].astype(float).corr(method="pearson")
        return [
            MetricCorrelation(metric_x=x, metric_y=y, coefficient=_optional(matrix.loc[x, y]))
            for x in CORRELATION_METRICS
            for y in CORRELATION_METRICS
        ]

    @staticmethod
    def limitations(crime_types: list[CrimeTypeMetric]) -> list[str]:
        exceeded = sum(item.exceeds_occurrence for item in crime_types)
        return [
            f"검거 건수에는 이전 연도 발생 사건의 검거가 포함될 수 있어 검거율이 100%를 넘을 수 있습니다. "
            f"원본 값을 삭제·보정하지 않고 그대로 사용합니다(자치구×죄종 {exceeded}건).",
            "인구는 주민등록 인구라 유동인구가 많은 도심(중구·종로구 등)은 인구 대비 범죄율과 CCTV 밀도가 함께 높게 나타납니다. "
            "생활인구 데이터는 이번 분석에 포함하지 않았습니다.",
            "범죄는 경찰서 소재지 기준으로 자치구에 합산하여 실제 관할구역 경계와 다를 수 있습니다.",
            f"CCTV는 {SOURCES['cctv'].reference_date} 누적, 범죄·인구는 2025년 기준이라 시점이 다릅니다.",
            "Min-Max 정규화는 25개 자치구 안의 상대 비교이며, 값이 모두 같은 지표는 0점으로 처리합니다.",
            "분모(인구·발생 건수)가 0이면 비율을 계산하지 않고(null) 해당 지표 점수를 0으로 둡니다.",
        ]
