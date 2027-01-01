"""분야별 운세·오행 궁합 풀이: 원국의 십성 비율·신살·합충(타고난 성향) + 올해 세운(올해 흐름)."""

from ..engine.saju_analysis_types import AnnualLuck
from .content.field_content import (
    AFFINITY_FIT_TEXT,
    AFFINITY_RELATION_TEXT,
    BUSINESS_LEAD_SHARE,
    BUSINESS_TEXT,
    CAREER_RESOURCE_NOTE,
    FIELD_YEAR_ADVICE,
    GROUP_HIGH_SHARE,
    GROUP_LOW_SHARE,
    HEALTH_HABIT,
    HEALTH_NOTE,
    HEALTH_SUMMARY,
    LEVEL_TEXT,
    LOVE_DOHWA_TEXT,
    LOVE_PALACE_TEXT,
    LOVE_YEAR_DAY_CLASH,
    LOVE_YEAR_DAY_COMBINATION,
    NOBLE_CODES,
    RELATIONSHIP_CLASH_NOTE,
    RELATIONSHIP_NOBLE_NOTE,
    STUDY_HWAGAE_NOTE,
    STUDY_MUNCHANG_NOTE,
    TRAVEL_CLASH_NOTE,
    TRAVEL_STABLE_TEXT,
    TRAVEL_YEAR_CLASH,
    TRAVEL_YEOKMA_TEXT,
    WEALTH_WEAK_NOTE,
)
from .reading_text_helper import ReadingTextHelper
from .reading_types import FIELD_CODES, INTERACTION_KINDS, AffinityReading, FieldCode, FieldReading, ReadingContext

STRONG_LEVELS = frozenset({"strong", "very_strong"})
WEAK_LEVELS = frozenset({"weak", "very_weak"})
YEAR_PREFIX = "올해는 "  # 앞 문장이 이미 '올해는'으로 시작할 때 반복하지 않습니다.


class FieldReadingBuilder:

    def __init__(self):
        pass

    def fields(self, ctx: ReadingContext) -> list[FieldReading]:
        annual = ctx.analysis.annual_luck[0] if ctx.analysis.annual_luck else None
        return [FieldReading(field=code, summary=self._summary(ctx, code), advice=self._advice(annual, code)) for code in FIELD_CODES]

    def affinities(self, ctx: ReadingContext) -> list[AffinityReading]:
        text = ReadingTextHelper()
        return [
            AffinityReading(
                element=item.element,
                tone=item.partner_fit,
                text=AFFINITY_RELATION_TEXT[item.relation_to_day_master].format(element=text.element_label(item.element))
                + AFFINITY_FIT_TEXT[item.partner_fit],
            )
            for item in ctx.analysis.element_affinities
        ]

    # ---------- 타고난 성향 ----------

    def _summary(self, ctx: ReadingContext, code: FieldCode) -> str:
        analysis = ctx.analysis
        shares = ctx.group_shares
        level = analysis.strength.level
        codes = ctx.sinsal_codes
        if code == "love":
            day = next(p for p in analysis.pillars if p.key == "day")
            return LOVE_PALACE_TEXT[day.branch_ten_god.group] + (LOVE_DOHWA_TEXT if "dohwa" in codes else "")
        if code == "wealth":
            grade = self._grade(shares["wealth"])
            return LEVEL_TEXT["wealth"][grade] + (WEALTH_WEAK_NOTE if grade == "high" and level in WEAK_LEVELS else "")
        if code == "career":
            note = CAREER_RESOURCE_NOTE if self._grade(shares["resource"]) == "high" else ""
            return LEVEL_TEXT["career"][self._grade(shares["officer"])] + note
        if code == "business":
            if level in STRONG_LEVELS and shares["output"] + shares["wealth"] >= BUSINESS_LEAD_SHARE:
                return BUSINESS_TEXT["lead"]
            return BUSINESS_TEXT["partner"] if level in WEAK_LEVELS else BUSINESS_TEXT["step"]
        if code == "health":
            element = analysis.elements.weakest[0]
            habit = ReadingTextHelper.particle(HEALTH_HABIT[element], "이/가")
            return HEALTH_SUMMARY.format(element=ReadingTextHelper.element_label(element), habit=habit) + HEALTH_NOTE
        if code == "relationships":
            text = LEVEL_TEXT["relationships"][self._grade(shares["peer"])]
            text += RELATIONSHIP_NOBLE_NOTE if codes & NOBLE_CODES else ""
            return text + (RELATIONSHIP_CLASH_NOTE if "clash" in ctx.natal_kinds else "")
        if code == "study":
            text = LEVEL_TEXT["study"][self._grade(shares["resource"])]
            text += STUDY_MUNCHANG_NOTE if "munchang" in codes else ""
            return text + (STUDY_HWAGAE_NOTE if "hwagae" in codes else "")
        # travel
        text = TRAVEL_YEOKMA_TEXT if "yeokma" in codes else TRAVEL_STABLE_TEXT
        return text + (TRAVEL_CLASH_NOTE if "clash" in ctx.natal_kinds else "")

    @staticmethod
    def _grade(share: float) -> str:
        if share >= GROUP_HIGH_SHARE:
            return "high"
        return "low" if share < GROUP_LOW_SHARE else "mid"

    # ---------- 올해 흐름 ----------

    @staticmethod
    def _advice(annual: AnnualLuck | None, code: FieldCode) -> str:
        if annual is None:
            return ""
        luck = annual.luck
        advice = FIELD_YEAR_ADVICE[code][luck.stem_ten_god.group]
        natal = [(INTERACTION_KINDS.get(i.category), i.positions) for i in luck.interactions]
        if code == "love":
            if any(kind == "combination" and "day" in positions for kind, positions in natal):
                return LOVE_YEAR_DAY_COMBINATION + advice.removeprefix(YEAR_PREFIX)
            if any(kind == "clash" and "day" in positions for kind, positions in natal):
                return LOVE_YEAR_DAY_CLASH + advice.removeprefix(YEAR_PREFIX)
        if code == "travel" and any(kind == "clash" for kind, _ in natal):
            return TRAVEL_YEAR_CLASH + advice.removeprefix(YEAR_PREFIX)
        return advice
