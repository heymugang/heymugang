"""용신·희신 분석(docs/saju-analysis-rules.md 7장). 억부와 조후를 서로 섞지 않고 각각 규칙대로만 판단합니다.

억부(抑扶) — 신강·신약 점수(strength_analyzer)에 따라
- balanced(45~55): 판단 보류(undetermined). 임의로 고르지 않습니다.
- 신강(55 이상): 인성 > 비겁 이면 재성(재극인), 그 밖에는 관성(관극비겁). 대안: 식상
- 신약(45 미만): 가장 무거운 설기·극 그룹이 관성이면 인성(살인상생), 식상이면 인성, 재성이면 비겁
조후(調候) — 월지 계절 기준(간이 조후, 궁통보감 전체 규칙은 적용하지 않음)
- 해·자·축월(겨울): 화 필요, 희신 목 / 사·오·미월(여름): 수 필요, 희신 금
- 필요 오행의 가중 비율이 20% 이상이면 satisfied, 그 밖의 계절은 not_required
희신 = 용신을 생하는 오행, 기신 = 용신을 극하는 오행
"""

from typing import Literal

from .element_table import ELEMENTS, ElementTable
from .manseryeok_types import FourPillars
from .saju_analysis_types import ElementBalance, StrengthAssessment, UsefulGodAnalysis, UsefulGodMethod
from .ten_god_calculator import TenGodCalculator

WINTER = {11, 0, 1}
SUMMER = {5, 6, 7}
JOHU_SATISFIED_PERCENT = 20.0


class UsefulGodSelector:

    def __init__(self):
        pass

    def analyze(self, pillars: FourPillars, strength: StrengthAssessment, elements: ElementBalance) -> UsefulGodAnalysis:
        eokbu = self.eokbu(pillars.day.index % 10, strength)
        johu = self.johu(pillars.month.index % 12, elements)
        agreement: Literal["agree", "differ", "not_comparable"]
        basis: Literal["eokbu", "johu", "balance_supplement"]
        method: UsefulGodMethod | None
        if eokbu.primary_element and johu.primary_element and johu.status == "required":
            agreement = "agree" if eokbu.primary_element == johu.primary_element else "differ"
        else:
            agreement = "not_comparable"

        if eokbu.status == "determined":
            basis, method = "eokbu", eokbu
        elif johu.status == "required":
            basis, method = "johu", johu
        else:
            basis, method = "balance_supplement", None
        if method is not None and method.primary_element and method.favorable_element and method.unfavorable_element:
            lucky = [method.primary_element, method.favorable_element]
            caution = [method.unfavorable_element]
        else:
            # 억부 보류 + 조후 불필요: 가중 비율이 가장 낮은 오행을 보충 대상으로 봅니다(동률이면 오행 순서).
            weakest = min(ELEMENTS, key=lambda e: (elements.weighted.percentages[e], ELEMENTS.index(e)))
            strongest = max(ELEMENTS, key=lambda e: (elements.weighted.percentages[e], -ELEMENTS.index(e)))
            lucky = [weakest]
            caution = [strongest] if strongest != weakest else []
        return UsefulGodAnalysis(
            eokbu=eokbu,
            johu=johu,
            agreement=agreement,
            lucky_basis=basis,
            lucky_elements=lucky,
            caution_elements=caution,
        )

    @staticmethod
    def eokbu(day_stem: int, strength: StrengthAssessment) -> UsefulGodMethod:
        groups = strength.group_weights
        level = strength.level
        if level == "balanced":
            return UsefulGodMethod("eokbu", "undetermined", None, None, None, [], ["balanced_strength"])
        if level in ("strong", "very_strong"):
            if groups["resource"] > groups["peer"]:
                primary_group, rationale, alternatives = "wealth", "strong_resource_heavy", []
            else:
                primary_group, rationale, alternatives = "officer", "strong_peer_heavy", ["output"]
        else:
            heaviest = max(("officer", "output", "wealth"), key=lambda g: (groups[g], g == "officer"))
            primary_group = "peer" if heaviest == "wealth" else "resource"
            rationale = f"weak_{heaviest}_heavy"
            alternatives = ["peer"] if primary_group == "resource" else ["resource"]
        primary = TenGodCalculator.element_of_group(day_stem, primary_group)
        return UsefulGodMethod(
            method="eokbu",
            status="determined",
            primary_element=ELEMENTS[primary],
            favorable_element=ELEMENTS[ElementTable.generated_by(primary)],
            unfavorable_element=ELEMENTS[ElementTable.controlled_by(primary)],
            alternatives=[ELEMENTS[TenGodCalculator.element_of_group(day_stem, g)] for g in alternatives],
            rationale_codes=[f"level_{level}", rationale],
        )

    @staticmethod
    def johu(month_branch: int, elements: ElementBalance) -> UsefulGodMethod:
        if month_branch in WINTER:
            needed, season = 1, "winter"  # 화
        elif month_branch in SUMMER:
            needed, season = 4, "summer"  # 수
        else:
            return UsefulGodMethod("johu", "not_required", None, None, None, [], ["season_mild"])
        percent = elements.weighted.percentages[ELEMENTS[needed]]
        status: Literal["satisfied", "required"] = "satisfied" if percent >= JOHU_SATISFIED_PERCENT else "required"
        return UsefulGodMethod(
            method="johu",
            status=status,
            primary_element=ELEMENTS[needed],
            favorable_element=ELEMENTS[ElementTable.generated_by(needed)],
            unfavorable_element=ELEMENTS[ElementTable.controlled_by(needed)],
            alternatives=[],
            rationale_codes=[f"season_{season}", f"needed_percent_{percent:.1f}"],
        )
