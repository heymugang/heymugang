"""POST /saju/chart 요청·응답 스키마. 필드명은 frontend/lib/saju-chart-types.ts 와 같아야 합니다.

- 산정 기준: docs/saju-manseryeok-rules.md(4주), docs/saju-analysis-rules.md(상세 분석)
- 출생 정보와 결과는 저장하지 않습니다. 이름은 받지 않습니다(extra="forbid").
- 오행 코드: wood·fire·earth·metal·water / 시각은 UTC(ISO 8601)이며 화면에서 한국 시간으로 표시합니다.
"""

from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EngineModel(BaseModel):
    """엔진 dataclass 를 속성 이름 그대로 읽어 오는 응답 모델의 공통 설정."""

    model_config = ConfigDict(from_attributes=True)


# ---------- 요청 ----------

class SajuChartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    calendar_type: Literal["solar", "lunar"]
    # 음력 2월 30일처럼 양력 날짜로 표현할 수 없는 값이 있어 연·월·일을 정수로 받습니다. 지원 범위는 엔진이 검사합니다.
    birth_year: int = Field(ge=1000, le=9999)
    birth_month: int = Field(ge=1, le=12)
    birth_day: int = Field(ge=1, le=31)
    birth_time: time | None = None  # 없으면 출생 시간 미상: 시주를 만들지 않습니다.
    is_leap_month: bool = False
    gender: Literal["female", "male"]
    zi_hour_rule: Literal["unified", "split"] = "unified"


# ---------- 기둥·십성 ----------

class ChartPillar(EngineModel):
    index: int
    name: str
    stem: str
    branch: str
    stem_hanja: str
    branch_hanja: str
    stem_element: str
    branch_element: str
    stem_yin_yang: str
    branch_yin_yang: str


class ChartTenGod(EngineModel):
    code: str
    name: str
    group: str


class ChartHiddenStem(EngineModel):
    stem: str
    element: str
    weight: float
    ten_god: ChartTenGod


class ChartPillarDetail(EngineModel):
    key: Literal["year", "month", "day", "hour"]
    pillar: ChartPillar
    stem_ten_god: ChartTenGod | None
    branch_ten_god: ChartTenGod
    hidden_stems: list[ChartHiddenStem]
    twelve_stage: str
    self_twelve_stage: str


class ChartDayMaster(EngineModel):
    stem: str
    stem_hanja: str
    element: str
    yin_yang: str


class ChartLunarDate(EngineModel):
    year: int
    month: int
    day: int
    is_leap_month: bool


class ChartMessage(BaseModel):
    code: str
    message: str


# ---------- 오행·신강약 ----------

class ChartElementDistribution(EngineModel):
    basis: str
    total_weight: float
    weights: dict[str, float]
    percentages: dict[str, float]


class ChartElementBalance(EngineModel):
    surface: ChartElementDistribution
    weighted: ChartElementDistribution
    strongest: list[str]
    weakest: list[str]
    missing: list[str]
    excessive: list[str]
    deficient: list[str]
    character_count: int


class ChartStrength(EngineModel):
    score: float
    level: str
    deuk_ryeong: bool
    deuk_ji: bool
    deuk_se: bool
    group_weights: dict[str, float]
    hour_known: bool


# ---------- 합충·신살·용신 ----------

class ChartInteraction(EngineModel):
    category: str
    name: str
    positions: list[str]
    characters: list[str]
    result_element: str | None


class ChartSinsal(EngineModel):
    code: str
    name: str
    kind: str
    basis: str
    positions: list[str]
    tone: str


class ChartUsefulGodMethod(EngineModel):
    method: str
    status: str
    primary_element: str | None
    favorable_element: str | None
    unfavorable_element: str | None
    alternatives: list[str]
    rationale_codes: list[str]


class ChartUsefulGod(EngineModel):
    eokbu: ChartUsefulGodMethod
    johu: ChartUsefulGodMethod
    agreement: str
    lucky_basis: str
    lucky_elements: list[str]
    caution_elements: list[str]


# ---------- 운 ----------

class ChartLuckPillar(EngineModel):
    pillar: ChartPillar
    stem_ten_god: ChartTenGod
    branch_ten_god: ChartTenGod
    twelve_stage: str
    interactions: list[ChartInteraction]
    element_roles: dict[str, str]


class ChartMajorLuckCycle(EngineModel):
    order: int
    start_age: int
    end_age: int
    start_date: date
    end_date: date
    luck: ChartLuckPillar


class ChartMajorLuck(EngineModel):
    direction: str
    days_to_jeol: float
    start_age: int
    start_age_precise: float
    start_date: date
    start_age_approximate: bool
    cycles: list[ChartMajorLuckCycle]


class ChartAnnualLuck(EngineModel):
    year: int
    age: int
    starts_at: datetime
    ends_at: datetime
    luck: ChartLuckPillar


class ChartMonthlyLuck(EngineModel):
    saju_year: int
    order: int
    jeol_name: str
    starts_at: datetime
    ends_at: datetime
    luck: ChartLuckPillar


class ChartMonthlyLuckYear(BaseModel):
    saju_year: int
    months: list[ChartMonthlyLuck]


class ChartAgeBandOverlap(EngineModel):
    order: int
    pillar_name: str
    overlap_years: float


class ChartAgeBand(EngineModel):
    decade: int
    age_from: int
    age_to: int
    date_from: date
    date_to: date
    timeline: str
    major_luck_overlaps: list[ChartAgeBandOverlap]
    dominant_cycle_order: int
    annual_pillars: dict[int, str]  # 양력 연도 → 세운 간지(JSON 에서는 키가 문자열)
    element_weights: dict[str, float]
    favorable_years: float
    caution_years: float
    coverage_complete: bool  # false 면 연령대 일부가 대운 계산 범위 밖(화면에 값 대신 안내)


# ---------- 궁합·행운 ----------

class ChartElementAffinity(EngineModel):
    element: str
    relation_to_day_master: str
    ten_god_group: str
    role: str
    partner_fit: str


class ChartLuckyInfo(EngineModel):
    basis: str
    elements: list[str]
    colors: list[str]
    directions: list[str]
    numbers: list[int]
    seasons: list[str]
    tastes: list[str]


# ---------- 규칙 기반 풀이(persona/reading, docs/saju-reading-rules.md) ----------
# 계산값과 별개의 문장 영역입니다. 외부 AI 없이 계산 결과 조합 규칙으로 만듭니다.

class ChartPersonalityReading(EngineModel):
    headline: str
    summary: str
    strengths: list[str]
    cautions: list[str]


class ChartLifetimeReading(EngineModel):
    summary: str
    paragraphs: list[str]


class ChartAgeBandReading(EngineModel):
    decade: int
    available: bool  # false 면 대운 계산 범위 부족으로 풀이 없음
    lines: list[str]


class ChartYearReading(EngineModel):
    year: int
    summary: str
    good_news: list[str]
    cautions: list[str]


class ChartMonthReading(EngineModel):
    saju_year: int
    order: int
    tone: Literal["positive", "neutral", "caution"]
    text: str


class ChartFieldReading(EngineModel):
    field: Literal["love", "wealth", "career", "business", "health", "relationships", "study", "travel"]
    summary: str
    advice: str


class ChartAffinityReading(EngineModel):
    element: str
    tone: Literal["positive", "neutral", "caution"]
    text: str


class ChartLetterReading(EngineModel):
    paragraphs: list[str]
    closing: str


class ChartReading(EngineModel):
    reading_version: str
    personality: ChartPersonalityReading
    lifetime: ChartLifetimeReading
    age_bands: list[ChartAgeBandReading]
    years: list[ChartYearReading]
    months: list[ChartMonthReading]
    fields: list[ChartFieldReading]
    affinities: list[ChartAffinityReading]
    letter: ChartLetterReading


# ---------- 응답 ----------

class SajuChartResponse(BaseModel):
    engine_version: str
    analysis_version: str
    calendar_type: Literal["solar", "lunar"]
    gender: Literal["female", "male"]
    solar_date: date
    lunar_date: ChartLunarDate
    birth_time: str | None  # "HH:MM", 미상이면 null
    hour_known: bool
    zi_hour_rule: Literal["unified", "split"]
    pillar_day_date: date
    reference_date: date  # 세운·월운·연령대 판단 기준일(한국 날짜)
    day_master: ChartDayMaster
    pillars: list[ChartPillarDetail]  # 시간 미상이면 year·month·day 3개
    elements: ChartElementBalance
    strength: ChartStrength
    interactions: list[ChartInteraction]
    nobles: list[ChartSinsal]
    sinsal: list[ChartSinsal]
    useful_god: ChartUsefulGod
    major_luck: ChartMajorLuck
    current_major_luck_order: int | None  # 기준일이 속한 대운 순번(대운 시작 전이면 null)
    annual_luck: list[ChartAnnualLuck]
    monthly_luck: list[ChartMonthlyLuckYear]
    current_saju_year: int | None
    age_bands: list[ChartAgeBand]
    element_affinities: list[ChartElementAffinity]
    lucky_info: ChartLuckyInfo
    warnings: list[ChartMessage]
    notes: list[ChartMessage]
    reading: ChartReading  # 규칙 기반 풀이 문장(계산값은 위 필드에만 있습니다)
