"""성격·평생 운세 풀이: 일간 × 강약 × 두드러진 십성 × 오행 과부족 × 용신 × 대운 흐름 × 합충 × 귀인·신살."""

from ..engine.element_table import ELEMENT_HANJA, ELEMENT_NAMES
from ..engine.saju_analysis_types import AgeBand
from .content.field_content import NOBLE_CODES, SINSAL_TEXT
from .content.personality_content import (
    DAY_MASTER_PROFILES,
    DOMINANT_GROUP_TEXT,
    ELEMENT_EXCESS_TEXT,
    ELEMENT_MISSING_TEXT,
    LIFETIME_CLOSING,
    LIFETIME_FLOW_TEXT,
    LUCKY_BASIS_TEXT,
    NATAL_INTERACTION_TEXT,
    STRENGTH_TEXT,
    USEFUL_ELEMENT_ACTIVITY,
    WEAKEST_GROUP_TEXT,
)
from .reading_text_helper import ReadingTextHelper
from .reading_types import LifetimeReading, PersonalityReading, ReadingContext

# 평생 운세에서 '좋은 시기'·'조심할 시기'로 꼽는 기준(10년 중 해당 기운 햇수)
FLOW_YEARS_THRESHOLD = 5.0
FLOW_MAX_DECADES = 2
MAX_CAUTIONS = 4
MAX_SINSAL_LINES = 2


class PersonalityReadingBuilder:

    def __init__(self):
        pass

    def personality(self, ctx: ReadingContext) -> PersonalityReading:
        analysis = ctx.analysis
        master = analysis.day_master
        profile = DAY_MASTER_PROFILES[master.stem]
        elements = analysis.elements

        headline = (
            f"{profile.image} 같은 {master.stem}{ELEMENT_NAMES[master.element]}"
            f"({master.stem_hanja}{ELEMENT_HANJA[master.element]})"
        )
        summary = " ".join([profile.core, STRENGTH_TEXT[analysis.strength.level]["summary"], DOMINANT_GROUP_TEXT[ctx.dominant_group]])

        cautions = list(profile.cautions)
        if elements.excessive:
            cautions.append(ELEMENT_EXCESS_TEXT[elements.excessive[0]])
        elif elements.missing:
            cautions.append(ELEMENT_MISSING_TEXT[elements.missing[0]])
        if ctx.weakest_group != ctx.dominant_group:
            cautions.append(WEAKEST_GROUP_TEXT[ctx.weakest_group])

        return PersonalityReading(headline=headline, summary=summary, strengths=list(profile.strengths), cautions=cautions[:MAX_CAUTIONS])

    def lifetime(self, ctx: ReadingContext) -> LifetimeReading:
        analysis = ctx.analysis
        master = analysis.day_master
        text = ReadingTextHelper()
        useful = analysis.useful_god

        summary = (
            f"{master.stem}{ELEMENT_NAMES[master.element]} 일간의 사주는 {LUCKY_BASIS_TEXT[useful.lucky_basis]} "
            f"{text.element_list(ctx.lucky_elements)} 기운을 보탤 때 흐름이 순해지는 구조예요."
        )
        johu = useful.johu.primary_element
        if useful.agreement == "differ" and johu and johu not in ctx.lucky_elements:
            summary += f" 계절의 균형(조후)으로 보면 {text.element_label(johu)} 기운도 함께 챙기면 좋아요."

        paragraphs = [self._flow(ctx)]
        interactions = [NATAL_INTERACTION_TEXT[kind] for kind in ("combination", "clash", "friction") if kind in ctx.natal_kinds]
        if interactions:
            paragraphs.append(" ".join(interactions[:2]))
        sinsal = self._sinsal_lines(ctx)
        if sinsal:
            paragraphs.append(" ".join(sinsal))
        activity = USEFUL_ELEMENT_ACTIVITY[ctx.lucky_elements[0]]
        paragraphs.append(
            f"평소 {text.particle(activity, '을/를')} 곁에 두면 도움 기운을 채우는 데 좋아요. "
            + text.pick(LIFETIME_CLOSING, ctx.seed, "lifetime_closing")
        )
        return LifetimeReading(summary=summary, paragraphs=paragraphs)

    @staticmethod
    def _flow(ctx: ReadingContext) -> str:
        bands = [band for band in ctx.analysis.age_bands if band.coverage_complete]
        good = [b for b in bands if b.favorable_years > b.caution_years and b.favorable_years >= FLOW_YEARS_THRESHOLD]
        caution = [b for b in bands if b.caution_years > b.favorable_years and b.caution_years >= FLOW_YEARS_THRESHOLD]
        good = sorted(good, key=lambda b: (b.caution_years - b.favorable_years, b.decade))[:FLOW_MAX_DECADES]
        caution = sorted(caution, key=lambda b: (b.favorable_years - b.caution_years, b.decade))[:FLOW_MAX_DECADES]

        def decades(items: list[AgeBand]) -> str:
            return ReadingTextHelper.join_korean([f"{band.decade}대" for band in sorted(items, key=lambda b: b.decade)])

        if good and caution:
            return LIFETIME_FLOW_TEXT["both"].format(good=decades(good), caution=decades(caution))
        if good:
            return LIFETIME_FLOW_TEXT["good_only"].format(good=decades(good))
        if caution:
            return LIFETIME_FLOW_TEXT["caution_only"].format(caution=decades(caution))
        return LIFETIME_FLOW_TEXT["even"]

    @staticmethod
    def _sinsal_lines(ctx: ReadingContext) -> list[str]:
        nobles = [code for code in SINSAL_TEXT if code in NOBLE_CODES and code in ctx.sinsal_codes]
        others = [code for code in SINSAL_TEXT if code not in NOBLE_CODES and code in ctx.sinsal_codes]
        return [SINSAL_TEXT[code] for code in (nobles + others)[:MAX_SINSAL_LINES]]
