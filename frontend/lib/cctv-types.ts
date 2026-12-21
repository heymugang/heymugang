// CCTV API 계약: backend/spokes/seoul/model 의 Pydantic 모델과 키·타입이 1:1 로 같아야 합니다.

// GET /cctv → backend/spokes/seoul/model/cctv_model.py
export type SourceName = "cctv" | "crime" | "population";

export type SourceDiagnosis = {
  source: SourceName;
  file_name: string;
  reference_date: string;
  source_url: string;
  raw_row_count: number;
  used_row_count: number;
  missing_count: number;
  duplicate_count: number;
};

export type DistrictData = {
  district: string;
  police_stations: string[];
  cctv_count: number;
  population: number;
  crime_count: number;
  arrest_count: number;
  murder_count: number;
  robbery_count: number;
  sexual_assault_count: number;
  theft_count: number;
  violence_count: number;
};

export type CctvSummary = {
  district_count: number;
  cctv_total: number;
  crime_total: number;
  population_total: number;
  sources: SourceDiagnosis[];
  districts: DistrictData[];
};

// GET /cctv/metrics → backend/spokes/seoul/model/metric_model.py
export type DemandWeights = {
  crime_rate: number;
  cctv_shortage: number;
  population: number;
  arrest_need: number;
};

export type DistrictMetric = {
  district: string;
  population: number;
  cctv_count: number;
  crime_count: number;
  arrest_count: number;
  crime_rate: number | null;
  cctv_density: number | null;
  arrest_rate: number | null;
  crime_rate_score: number;
  cctv_shortage_score: number;
  population_score: number;
  arrest_need_score: number;
  demand_score: number;
  rank: number;
};

export type CrimeTypeMetric = {
  district: string;
  crime_type: string;
  occurrence_count: number;
  arrest_count: number;
  arrest_rate: number | null;
  exceeds_occurrence: boolean;
};

export type MetricCorrelation = {
  metric_x: string;
  metric_y: string;
  coefficient: number | null;
};

export type CctvMetrics = {
  weights: DemandWeights;
  districts: DistrictMetric[];
  crime_types: CrimeTypeMetric[];
  correlations: MetricCorrelation[];
  limitations: string[];
};

// POST /cctv → backend/spokes/seoul/model/allocation_request.py, allocation_result.py
export type StrategyName = "equal" | "proportional" | "weighted" | "greedy" | "integer_programming" | "genetic";

export type AllocationRequest = {
  plan_year: number; // 설치 계획 연도(라벨). 분석 데이터 시점은 바뀌지 않습니다.
  total_units: number;
  min_units: number;
  max_units: number;
  strategy: StrategyName;
  weights?: DemandWeights;
};

export type DistrictAllocation = {
  district: string;
  demand_score: number;
  demand_rank: number;
  cctv_count: number;
  allocated_count: number;
  cctv_count_after: number;
};

export type ValidationCheck = {
  name: string;
  passed: boolean;
  required: boolean;
  detail: string;
};

export type StrategyResult = {
  strategy: StrategyName;
  objective_value: number;
  total_allocated: number;
  min_allocated: number;
  max_allocated: number;
  is_valid: boolean;
  checks: ValidationCheck[];
  allocations: DistrictAllocation[];
};

// POST /cctv/map → backend/spokes/seoul/model/allocation_result.py 의 AllocationMap
export type AllocationMap = {
  plan_year: number;
  strategy: StrategyName;
  total_allocated: number;
  district_count: number;
  max_allocated: number;
  boundary_source: string;
  html: string;
};

// 백엔드 AllocationRequest 기본값과 같은 설계안 조건(2027년 계획, 1,000대, 구별 10~150대, 정수계획법)
// 계획 연도 입력 범위(MIN/MAX_PLAN_YEAR)도 백엔드와 같습니다.
export const PLAN_YEAR_RANGE = { min: 2026, max: 2035 } as const;
export const DEFAULT_ALLOCATION_REQUEST: AllocationRequest = {
  plan_year: 2027,
  total_units: 1000,
  min_units: 10,
  max_units: 150,
  strategy: "integer_programming",
};

export type AllocationResult = {
  plan_year: number;
  district_count: number;
  total_units: number;
  min_units: number;
  max_units: number;
  weights: DemandWeights;
  condition_checks: ValidationCheck[];
  result: StrategyResult;
  comparisons: StrategyResult[];
  limitations: string[];
};

// POST /cctv/simulation → backend/spokes/seoul/model/allocation_result.py 의 AllocationSimulation
export type AllocationSimulation = {
  allocation: AllocationResult;
  map: AllocationMap;
};

// 화면 표시용 라벨과 포맷 (값 가공 없음)
export const SOURCE_LABELS: Record<SourceName, string> = {
  cctv: "CCTV 설치현황",
  crime: "5대 범죄 발생·검거",
  population: "주민등록 인구",
};

export const CRIME_TYPE_LABELS: Record<string, string> = {
  murder: "살인",
  robbery: "강도",
  sexual_assault: "강간·추행",
  theft: "절도",
  violence: "폭력",
};

export const WEIGHT_LABELS: Record<keyof DemandWeights, string> = {
  crime_rate: "인구 대비 범죄 발생률",
  cctv_shortage: "CCTV 부족도",
  population: "인구수",
  arrest_need: "검거율 보완 필요도",
};

export const METRIC_LABELS: Record<string, string> = {
  population: "인구",
  cctv_count: "CCTV",
  crime_count: "범죄 발생",
  arrest_count: "검거",
  crime_rate: "범죄율",
  cctv_density: "CCTV 밀도",
  arrest_rate: "검거율",
  demand_score: "수요 점수",
};

export const STRATEGIES: { name: StrategyName; label: string; description: string }[] = [
  { name: "integer_programming", label: "정수계획법", description: "Σ 수요 점수 × 배분 대수를 최대화하는 최적해 (핵심)" },
  { name: "greedy", label: "탐욕 알고리즘", description: "남은 1대씩 수요 점수가 가장 높은 구에 배분" },
  { name: "weighted", label: "가중치 배분", description: "치안 수요 점수에 비례해 배분" },
  { name: "proportional", label: "비례 배분", description: "2025년 범죄 발생 건수에 비례해 배분" },
  { name: "genetic", label: "유전 알고리즘", description: "선택·교차·돌연변이를 반복하여 배분 결과 탐색" },
  { name: "equal", label: "균등 배분", description: "모든 자치구에 같은 대수 배분 (기준선)" },
];

export const strategyLabel = (name: StrategyName) =>
  STRATEGIES.find((strategy) => strategy.name === name)?.label ?? name;

export const formatNumber = (value: number) => value.toLocaleString("ko-KR");
export const formatDecimal = (value: number | null, digits = 1) =>
  value === null ? "—" : value.toLocaleString("ko-KR", { minimumFractionDigits: digits, maximumFractionDigits: digits });
export const formatPercent = (ratio: number | null, digits = 1) =>
  ratio === null ? "—" : `${(ratio * 100).toFixed(digits)}%`;
