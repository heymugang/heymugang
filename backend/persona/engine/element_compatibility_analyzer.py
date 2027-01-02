"""오행 상생·상극 및 궁합 기초 데이터(docs/saju-analysis-rules.md 11장). 점수는 매기지 않고 근거 요소만 나열합니다.

- affinities: 오행 5개 각각이 이 사람 일간과 맺는 관계(상생·상극·십성 그룹)와 용신 기준 역할
  → partner_fit: 행운 오행(useful·favorable)이면 positive, 주의 오행이면 caution, 그 밖 neutral
- compare: 두 사람의 일간 오행 관계, 일주·연주끼리의 천간합충·지지 합충형파해,
  한쪽의 없는 오행을 상대가 가졌는지, 상대 일간 오행이 내 행운·주의 오행인지
"""

from typing import Literal

from .element_table import ELEMENTS, ElementTable
from .interaction_detector import InteractionDetector
from .manseryeok_types import Pillar
from .saju_analysis_types import (
    CompatibilityBasis,
    CompatibilityFactor,
    ElementAffinity,
    SajuAnalysis,
    Tone,
    UsefulGodAnalysis,
)
from .ten_god_calculator import TenGodCalculator

POSITIVE = {"stem_combination", "six_combination", "half_harmony"}
CAUTION = {"stem_clash", "clash", "punishment", "destruction", "harm"}


class ElementCompatibilityAnalyzer:

    def __init__(self):
        pass

    @staticmethod
    def affinities(day_stem: int, useful: UsefulGodAnalysis) -> list[ElementAffinity]:
        day_element = ElementTable.stem_element(day_stem)
        rows = []
        for index, element in enumerate(ELEMENTS):
            role: Literal["useful", "favorable", "unfavorable", "neutral"]
            fit: Tone
            if useful.lucky_elements and element == useful.lucky_elements[0]:
                role, fit = "useful", "positive"
            elif element in useful.lucky_elements[1:]:
                role, fit = "favorable", "positive"
            elif element in useful.caution_elements:
                role, fit = "unfavorable", "caution"
            else:
                role, fit = "neutral", "neutral"
            rows.append(
                ElementAffinity(
                    element=element,
                    relation_to_day_master=ElementTable.relation(day_element, index),
                    ten_god_group=TenGodCalculator.group_of_element(day_stem, index),
                    role=role,
                    partner_fit=fit,
                )
            )
        return rows

    def compare(self, first: SajuAnalysis, second: SajuAnalysis) -> CompatibilityBasis:
        def pillar_of(analysis: SajuAnalysis, key: str) -> Pillar:
            return next(p.pillar for p in analysis.pillars if p.key == key)

        a_element = ElementTable.stem_element(pillar_of(first, "day").index % 10)
        b_element = ElementTable.stem_element(pillar_of(second, "day").index % 10)
        factors: list[CompatibilityFactor] = []
        detector = InteractionDetector()
        for key in ("day", "year"):
            x, y = pillar_of(first, key), pillar_of(second, key)
            pair = [("first", x.index % 10, x.index % 12), ("second", y.index % 10, y.index % 12)]
            for found in detector.detect(pair):
                tone: Tone = "positive" if found.category in POSITIVE else "caution" if found.category in CAUTION else "neutral"
                factors.append(CompatibilityFactor(f"{key}_pillar_{found.category}", tone, found.name))
        for owner, own, other in (("first", first, second), ("second", second, first)):
            supplied = [e for e in own.elements.missing if e not in other.elements.missing]
            if supplied:
                factors.append(CompatibilityFactor(f"{owner}_missing_supplied", "positive", ",".join(supplied)))
        for owner, own, partner_element in (("first", first, b_element), ("second", second, a_element)):
            element = ELEMENTS[partner_element]
            if element in own.useful_god.lucky_elements:
                factors.append(CompatibilityFactor(f"partner_day_master_is_{owner}_lucky", "positive", element))
            elif element in own.useful_god.caution_elements:
                factors.append(CompatibilityFactor(f"partner_day_master_is_{owner}_caution", "caution", element))
        return CompatibilityBasis(
            day_master_relation=ElementTable.relation(a_element, b_element),
            reverse_day_master_relation=ElementTable.relation(b_element, a_element),
            factors=factors,
        )
