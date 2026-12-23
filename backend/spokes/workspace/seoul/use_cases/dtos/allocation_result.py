from pydantic import BaseModel

from ...domain.constants.allocation_constants import StrategyName
from ...domain.vos.demand_weights import DemandWeights


# POST /cctv 응답 스키마. 필드명은 영어 snake_case 이며 frontend/lib/cctv-types.ts 의 TypeScript 타입과 1:1 로 같아야 합니다.


class DistrictAllocation(BaseModel):
    district: str
    demand_score: float
    demand_rank: int
    cctv_count: int  # 2026년 6월 누적 설치 대수
    allocated_count: int  # 추가 배분 대수
    cctv_count_after: int  # 배분 후 대수


# Chain of Responsibility 검증 결과 한 건
class ValidationCheck(BaseModel):
    name: str  # district_count, integer, min_units, max_units, total_units, demand_order
    passed: bool
    required: bool  # True 면 제약조건(실패 시 결과를 내보내지 않음), False 면 참고 지표
    detail: str


class StrategyResult(BaseModel):
    strategy: StrategyName
    objective_value: float  # Σ 수요 점수 × 배분 대수
    total_allocated: int
    min_allocated: int
    max_allocated: int
    is_valid: bool  # required 검증을 모두 통과했는지
    checks: list[ValidationCheck]
    allocations: list[DistrictAllocation]  # 자치구 순서(종로구 → 강동구)


# POST /cctv/map 응답: 선택한 알고리즘의 배분 결과를 그린 Folium 단계구분도 HTML
class AllocationMap(BaseModel):
    plan_year: int  # 설치 계획 연도(라벨)
    strategy: StrategyName
    total_allocated: int
    district_count: int  # 지도에 매핑된 자치구 수(25)
    max_allocated: int  # 범례 최댓값
    boundary_source: str  # 자치구 경계 데이터 출처·라이선스
    html: str  # sandbox iframe(srcdoc)에 넣는 독립 HTML 문서


class AllocationResult(BaseModel):
    plan_year: int  # 설치 계획 연도(라벨). 분석 데이터는 CCTV 2026.6 · 범죄·인구 2025 실측값
    district_count: int  # 분석 대상 자치구 수
    total_units: int
    min_units: int
    max_units: int
    weights: DemandWeights
    condition_checks: list[ValidationCheck]  # 입력 조건 검증(ConditionHandler) 결과
    result: StrategyResult  # 요청한 알고리즘의 결과
    comparisons: list[StrategyResult]  # 5개 알고리즘 비교(목적함수 내림차순)
    limitations: list[str]


# POST /cctv/simulation 응답: 09 지도 시뮬레이션(배분 결과 + 같은 계산으로 그린 지도)
class AllocationSimulation(BaseModel):
    allocation: AllocationResult
    map: AllocationMap
