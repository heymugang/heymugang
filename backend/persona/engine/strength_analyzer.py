"""신강·신약 판단(docs/saju-analysis-rules.md 4장).

점수 = (일간을 제외한 가중 점수 중 비겁·인성 비율) × 100. 가중 방식은 오행 가중 분포와 같습니다(월지 2점, 지장간 비율).
- 70 이상 very_strong, 55 이상 strong, 45 이상 balanced, 30 이상 weak, 그 밖 very_weak
- 득령: 월지 정기가 비겁·인성 / 득지: 일지 정기가 비겁·인성 / 득세: 월지·일지·일간을 뺀 글자(천간, 지지 정기) 중 비겁·인성이 절반 이상
"""

from typing import Literal

from .element_table import ElementTable
from .five_element_analyzer import FiveElementAnalyzer
from .manseryeok_types import FourPillars
from .saju_analysis_types import StrengthAssessment
from .ten_god_calculator import GROUPS, TenGodCalculator

SUPPORT_GROUPS = ("peer", "resource")


class StrengthAnalyzer:

    def __init__(self):
        pass

    def assess(self, pillars: FourPillars) -> StrengthAssessment:
        day_stem = pillars.day.index % 10
        groups = dict.fromkeys(GROUPS, 0.0)
        for key, kind, stem, weight in FiveElementAnalyzer().weighted_positions(pillars):
            if key == "day" and kind == "stem":
                continue
            groups[TenGodCalculator.group_of_element(day_stem, ElementTable.stem_element(stem))] += weight
        total = sum(groups.values())
        score = round(sum(groups[g] for g in SUPPORT_GROUPS) / total * 100, 1)

        def supports(branch: int) -> bool:
            return TenGodCalculator.for_branch(day_stem, branch).group in SUPPORT_GROUPS

        others = [pillars.year.index % 10, pillars.month.index % 10]
        other_branches = [pillars.year.index % 12]
        if pillars.hour is not None:
            others.append(pillars.hour.index % 10)
            other_branches.append(pillars.hour.index % 12)
        support_count = sum(TenGodCalculator.for_stem(day_stem, s).group in SUPPORT_GROUPS for s in others)
        support_count += sum(supports(b) for b in other_branches)
        return StrengthAssessment(
            score=score,
            level=self.level(score),
            deuk_ryeong=supports(pillars.month.index % 12),
            deuk_ji=supports(pillars.day.index % 12),
            deuk_se=support_count * 2 >= len(others) + len(other_branches),
            group_weights={g: round(w, 6) for g, w in groups.items()},
            hour_known=pillars.hour is not None,
        )

    @staticmethod
    def level(score: float) -> Literal["very_strong", "strong", "balanced", "weak", "very_weak"]:
        if score >= 70:
            return "very_strong"
        if score >= 55:
            return "strong"
        if score >= 45:
            return "balanced"
        if score >= 30:
            return "weak"
        return "very_weak"
