from pydantic import BaseModel

from ...domain.vos.demand_weights import DemandWeights


# 05. 자치구별 지표 비교 API 계약. 필드명은 영어 snake_case 이며 frontend/lib/cctv-types.ts 의 TypeScript 타입과 1:1 로 같아야 합니다.


# 자치구 한 곳의 지표와 수요 점수 (산점도 데이터로도 사용)
class DistrictMetric(BaseModel):
    district: str
    population: int
    cctv_count: int
    crime_count: int  # 발생 건수
    arrest_count: int  # 검거 건수
    crime_rate: float | None  # 인구 10만 명당 발생 건수. 인구가 0이면 None
    cctv_density: float | None  # 인구 1천 명당 CCTV 대수. 인구가 0이면 None
    arrest_rate: float | None  # 검거 / 발생 비율. 1(100%)을 넘을 수 있음. 발생이 0이면 None
    crime_rate_score: float  # 0~1 Min-Max
    cctv_shortage_score: float  # 0~1, 1 − 정규화 CCTV 밀도
    population_score: float  # 0~1 Min-Max
    arrest_need_score: float  # 0~1, 1 − 정규화 검거율
    demand_score: float  # 가중합(0~1)
    rank: int  # 수요 점수 내림차순 순위(1 = 가장 높음)


# 히트맵 한 칸: 자치구 × 죄종
class CrimeTypeMetric(BaseModel):
    district: str
    crime_type: str  # murder, robbery, sexual_assault, theft, violence
    occurrence_count: int
    arrest_count: int
    arrest_rate: float | None  # 발생이 0이면 None
    exceeds_occurrence: bool  # 검거 > 발생 (원본 값 그대로 유지)


# 상관관계 행렬 한 칸 (Pearson)
class MetricCorrelation(BaseModel):
    metric_x: str
    metric_y: str
    coefficient: float | None  # 한쪽 값이 모두 같아 계산할 수 없으면 None


# GET /cctv/metrics 응답 스키마
class CctvMetrics(BaseModel):
    weights: DemandWeights
    districts: list[DistrictMetric]  # rank 오름차순
    crime_types: list[CrimeTypeMetric]  # 25개 구 × 5대 범죄
    correlations: list[MetricCorrelation]
    limitations: list[str]  # 통계적 한계(화면 안내 문구)
