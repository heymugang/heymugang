"""규칙 기반 사주 풀이 결과 자료형. 규칙: docs/saju-reading-rules.md

- 풀이는 계산 엔진 결과(SajuAnalysis)에서만 만들고, 계산값을 바꾸지 않습니다(문장만 만듭니다).
- 이름·생년월일·출생 시각은 풀이에 쓰지 않습니다.
"""

from dataclasses import dataclass, field
from typing import Literal

from ..engine.saju_analysis_types import PillarDetail, SajuAnalysis

ReadingTone = Literal["positive", "neutral", "caution"]
FieldCode = Literal["love", "wealth", "career", "business", "health", "relationships", "study", "travel"]
FIELD_CODES: tuple[FieldCode, ...] = ("love", "wealth", "career", "business", "health", "relationships", "study", "travel")


@dataclass(frozen=True)
class PersonalityReading:
    headline: str  # 일간 이미지 한 줄
    summary: str
    strengths: list[str]
    cautions: list[str]


@dataclass(frozen=True)
class LifetimeReading:
    summary: str
    paragraphs: list[str]


@dataclass(frozen=True)
class AgeBandReading:
    decade: int
    available: bool  # 대운 계산 범위가 부족한 연령대는 False(문장 없음)
    lines: list[str]  # 3줄


@dataclass(frozen=True)
class YearReading:
    year: int
    summary: str
    good_news: list[str]
    cautions: list[str]


@dataclass(frozen=True)
class MonthReading:
    saju_year: int
    order: int  # 1=인월 … 12=축월
    tone: ReadingTone
    text: str


@dataclass(frozen=True)
class FieldReading:
    field: FieldCode
    summary: str  # 타고난 성향(원국)
    advice: str  # 올해 흐름


@dataclass(frozen=True)
class AffinityReading:
    element: str
    tone: ReadingTone
    text: str


@dataclass(frozen=True)
class LetterReading:
    paragraphs: list[str]
    closing: str


@dataclass(frozen=True)
class SajuReading:
    reading_version: str
    personality: PersonalityReading
    lifetime: LifetimeReading
    age_bands: list[AgeBandReading]
    years: list[YearReading]
    months: list[MonthReading]
    fields: list[FieldReading]
    affinities: list[AffinityReading]
    letter: LetterReading


@dataclass(frozen=True)
class ReadingContext:
    """여러 풀이 빌더가 함께 쓰는 판단 재료(계산 결과에서 한 번만 뽑습니다)."""

    analysis: SajuAnalysis
    seed: str  # 문구 선택용(네 기둥 간지 인덱스로 만든 값, 개인정보 아님)
    group_shares: dict[str, float]  # 십성 그룹별 비율(%), 일간 제외
    dominant_group: str
    weakest_group: str
    sinsal_codes: frozenset[str]  # 귀인·신살 코드
    natal_kinds: frozenset[str]  # 원국 합·충·마찰 종류: combination, clash, friction
    month_pillar: PillarDetail | None
    lucky_elements: list[str] = field(default_factory=list)
    caution_elements: list[str] = field(default_factory=list)


# 합·충·형·파·해 분류 → 풀이에서 쓰는 세 갈래
INTERACTION_KINDS: dict[str, str] = {
    "stem_combination": "combination",
    "six_combination": "combination",
    "three_harmony": "combination",
    "half_harmony": "combination",
    "directional_harmony": "combination",
    "stem_clash": "clash",
    "clash": "clash",
    "punishment": "friction",
    "self_punishment": "friction",
    "destruction": "friction",
    "harm": "friction",
}
NATAL_POSITIONS = ("year", "month", "day", "hour")
