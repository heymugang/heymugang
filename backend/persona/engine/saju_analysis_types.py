"""사주 상세 분석 결과 자료형. 산정 근거: docs/saju-analysis-rules.md

- 모든 코드 값은 영어 snake_case, 화면 표시용 이름(name)만 한글입니다.
- 위치 키: "year" | "month" | "day" | "hour" (출생 시간 미상이면 hour 항목을 만들지 않습니다)
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal

from .manseryeok_types import Pillar

Gender = Literal["female", "male"]
PillarKey = Literal["year", "month", "day", "hour"]
Tone = Literal["positive", "neutral", "caution"]


# ---------- 오행 ----------

@dataclass(frozen=True)
class ElementDistribution:
    basis: Literal["surface", "weighted"]
    total_weight: float
    weights: dict[str, float]  # 오행 코드 → 점수
    percentages: dict[str, float]  # 오행 코드 → 퍼센트(소수 첫째 자리, 합계 100.0)


@dataclass(frozen=True)
class ElementBalance:
    surface: ElementDistribution  # 겉으로 보이는 글자 수(천간·지지 각 1)
    weighted: ElementDistribution  # 지장간·월령 가중
    strongest: list[str]
    weakest: list[str]
    missing: list[str]  # 겉글자에 하나도 없는 오행
    excessive: list[str]  # 가중 30% 이상
    deficient: list[str]  # 가중 10% 이하
    character_count: int  # 8 또는 6(시간 미상)


# ---------- 일간·십성·십이운성 ----------

@dataclass(frozen=True)
class DayMaster:
    stem: str
    stem_hanja: str
    element: str
    yin_yang: str


@dataclass(frozen=True)
class TenGod:
    code: str  # bigyeon, geopjae, siksin, sanggwan, pyeonjae, jeongjae, pyeongwan, jeonggwan, pyeonin, jeongin
    name: str
    group: str  # peer, output, wealth, officer, resource


@dataclass(frozen=True)
class HiddenStem:
    stem: str
    element: str
    weight: float
    ten_god: TenGod


@dataclass(frozen=True)
class PillarDetail:
    key: PillarKey
    pillar: Pillar
    stem_ten_god: TenGod | None  # 일간 자신(일주 천간)은 None
    branch_ten_god: TenGod  # 지지 정기 기준
    hidden_stems: list[HiddenStem]
    twelve_stage: str  # 일간 기준(봉법)
    self_twelve_stage: str  # 그 기둥 천간 기준(좌법)


@dataclass(frozen=True)
class StrengthAssessment:
    score: float  # 0~100, 일간을 돕는 비겁·인성 가중 비율
    level: Literal["very_strong", "strong", "balanced", "weak", "very_weak"]
    deuk_ryeong: bool  # 월지 정기가 비겁·인성
    deuk_ji: bool  # 일지 정기가 비겁·인성
    deuk_se: bool  # 나머지 글자 중 비겁·인성이 절반 이상
    group_weights: dict[str, float]  # peer/output/wealth/officer/resource 가중치(일간 제외)
    hour_known: bool


# ---------- 합·충·형·파·해, 신살·귀인 ----------

@dataclass(frozen=True)
class Interaction:
    category: Literal["stem_combination", "stem_clash", "six_combination", "three_harmony", "half_harmony",
                      "directional_harmony", "clash", "punishment", "self_punishment", "destruction", "harm"]
    name: str
    positions: list[PillarKey]
    characters: list[str]
    result_element: str | None = None


@dataclass(frozen=True)
class SinsalItem:
    code: str
    name: str
    kind: Literal["noble", "sinsal"]
    basis: str  # day_stem, month_branch, year_branch, day_branch, day_pillar
    positions: list[PillarKey]
    tone: Tone


# ---------- 용신 ----------

@dataclass(frozen=True)
class UsefulGodMethod:
    method: Literal["eokbu", "johu"]
    status: Literal["determined", "undetermined", "required", "satisfied", "not_required"]
    primary_element: str | None  # 용신
    favorable_element: str | None  # 희신(용신을 생하는 오행)
    unfavorable_element: str | None  # 기신(용신을 극하는 오행)
    alternatives: list[str]
    rationale_codes: list[str]


@dataclass(frozen=True)
class UsefulGodAnalysis:
    eokbu: UsefulGodMethod
    johu: UsefulGodMethod
    agreement: Literal["agree", "differ", "not_comparable"]
    # 행운·궁합 기초 데이터가 쓰는 기준(우선순위: 억부 확정 → 조후 필요 → 가장 약한 오행 보충). 최종 해석 판단이 아닙니다.
    lucky_basis: Literal["eokbu", "johu", "balance_supplement"]
    lucky_elements: list[str]
    caution_elements: list[str]


# ---------- 대운·세운·월운·연령대 ----------

@dataclass(frozen=True)
class LuckPillar:
    pillar: Pillar
    stem_ten_god: TenGod
    branch_ten_god: TenGod
    twelve_stage: str
    interactions: list[Interaction]  # 원국 지지·천간과의 합충형파해
    element_roles: dict[str, str]  # {"stem": useful|favorable|unfavorable|neutral, "branch": ...}


@dataclass(frozen=True)
class MajorLuckCycle:
    order: int  # 1부터
    start_age: int  # 만 나이
    end_age: int
    start_date: date
    end_date: date
    luck: LuckPillar


@dataclass(frozen=True)
class MajorLuck:
    direction: Literal["forward", "backward"]
    days_to_jeol: float
    start_age: int  # 대운수(만 나이)
    start_age_precise: float  # 일수 / 3 (년)
    start_date: date
    start_age_approximate: bool  # 출생 시간 미상이면 ±2개월 오차 가능
    cycles: list[MajorLuckCycle]


@dataclass(frozen=True)
class AnnualLuck:
    year: int
    age: int  # 그해 생일이 지난 뒤의 만 나이
    starts_at: datetime  # 입춘(UTC)
    ends_at: datetime
    luck: LuckPillar


@dataclass(frozen=True)
class MonthlyLuck:
    saju_year: int
    order: int  # 1=인월 … 12=축월
    jeol_name: str
    starts_at: datetime
    ends_at: datetime
    luck: LuckPillar


@dataclass(frozen=True)
class AgeBandCycleOverlap:
    order: int
    pillar_name: str
    overlap_years: float


@dataclass(frozen=True)
class AgeBand:
    decade: int  # 10, 20, … 90
    age_from: int
    age_to: int
    date_from: date
    date_to: date
    timeline: Literal["past", "current", "future", "unknown"]
    major_luck_overlaps: list[AgeBandCycleOverlap]
    dominant_cycle_order: int
    annual_pillars: dict[int, str]  # 양력 연도 → 세운 간지(입춘 기준 연도)
    element_weights: dict[str, float]  # 겹치는 대운 천간·지지 오행(겹친 햇수 가중)
    favorable_years: float  # 대운 천간·지지 중 행운 오행에 해당하는 햇수 가중 합
    caution_years: float
    coverage_complete: bool  # 연령대 전체 기간이 대운(또는 대운 전 월주)으로 빠짐없이 계산됐는지


# ---------- 궁합·행운 ----------

@dataclass(frozen=True)
class ElementAffinity:
    element: str
    relation_to_day_master: str  # same, generates, generated_by, controls, controlled_by
    ten_god_group: str
    role: Literal["useful", "favorable", "unfavorable", "neutral"]
    partner_fit: Tone  # 이 오행이 일간인 상대와의 기초 궁합 성향


@dataclass(frozen=True)
class CompatibilityFactor:
    code: str
    tone: Tone
    detail: str


@dataclass(frozen=True)
class CompatibilityBasis:
    """두 사람 명식의 궁합 기초 데이터(점수 없음, 해석 문장은 규칙 기반 풀이·화면 단계에서)."""

    day_master_relation: str  # 첫 사람 일간 입장에서 상대 일간 오행과의 관계
    reverse_day_master_relation: str
    factors: list[CompatibilityFactor]


@dataclass(frozen=True)
class LuckyInfo:
    basis: str
    elements: list[str]
    colors: list[str]
    directions: list[str]
    numbers: list[int]
    seasons: list[str]
    tastes: list[str]


# ---------- 전체 ----------

@dataclass(frozen=True)
class SajuAnalysis:
    analysis_version: str
    gender: Gender
    day_master: DayMaster
    pillars: list[PillarDetail]
    elements: ElementBalance
    strength: StrengthAssessment
    interactions: list[Interaction]
    nobles: list[SinsalItem]
    sinsal: list[SinsalItem]
    useful_god: UsefulGodAnalysis
    major_luck: MajorLuck
    annual_luck: list[AnnualLuck]
    monthly_luck: dict[int, list[MonthlyLuck]]  # 사주 연도 → 12개월
    current_saju_year: int | None
    age_bands: list[AgeBand]
    element_affinities: list[ElementAffinity]
    lucky_info: LuckyInfo
    notes: list[str] = field(default_factory=list)
