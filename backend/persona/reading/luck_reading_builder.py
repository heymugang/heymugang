"""연령대(대운)·올해/내년(세운)·월별(월운) 풀이: 운 간지의 십성 × 오행 역할(용신·기신) × 원국과의 합충."""

from ..engine.saju_analysis_types import AgeBand, AnnualLuck, Interaction, LuckPillar, MonthlyLuck
from .content.luck_content import (
    BAND_FLOW_TEXT,
    GROUP_ADVICE,
    GROUP_LUCK_THEME,
    LIFE_STAGE,
    LUCK_INTERACTION_TEXT,
    MONTH_CLASH_TEXT,
    MONTH_COMBINATION_TEXT,
    MONTH_ROLE_TEXT,
    POSITION_MEANING,
    TEN_GOD_LUCK,
    YEAR_FALLBACK_CAUTION,
    YEAR_FALLBACK_GOOD,
    YEAR_FRICTION_CAUTION,
    YEAR_INTERACTION_CAUTION,
    YEAR_INTERACTION_GOOD,
    YEAR_ROLE_TEXT,
)
from .reading_text_helper import ReadingTextHelper
from .reading_types import (
    INTERACTION_KINDS,
    NATAL_POSITIONS,
    AgeBandReading,
    MonthReading,
    ReadingContext,
    ReadingTone,
    YearReading,
)

STRONG_FLOW_YEARS = 6.0  # 10년 중 이 햇수 이상이면 '길게 들어오는' 흐름
GOOD_ROLES = frozenset({"useful", "favorable"})
MAX_YEAR_ITEMS = 3
MIN_YEAR_ITEMS = 2


class LuckReadingBuilder:

    def __init__(self):
        pass

    # ---------- 연령대 ----------

    def age_bands(self, ctx: ReadingContext) -> list[AgeBandReading]:
        return [self._age_band(ctx, band) for band in ctx.analysis.age_bands]

    def _age_band(self, ctx: ReadingContext, band: AgeBand) -> AgeBandReading:
        # 대운 계산 범위가 부족한 연령대는 잘못된 풀이를 만들지 않습니다.
        if not band.coverage_complete:
            return AgeBandReading(decade=band.decade, available=False, lines=[])
        text = ReadingTextHelper()
        stage = text.particle(LIFE_STAGE[band.decade], "이에요/예요")

        luck = self._dominant_luck(ctx, band)
        if luck is None:
            month = ctx.month_pillar
            month_name = month.pillar.name if month else "월주"
            first = f"{stage}. 대운이 시작되기 전이라 태어난 달의 기운({month_name})이 바탕이 돼요."
            advice_group = month.branch_ten_god.group if month else ctx.dominant_group
            kinds: list[str] = []
        else:
            theme = text.particle(GROUP_LUCK_THEME[luck.stem_ten_god.group], "을/를")
            first = f"{stage}. 이 시기를 이끄는 {luck.pillar.name} 대운은 {theme} 가져와요."
            advice_group = luck.branch_ten_god.group
            kinds = self._kinds(luck.interactions)

        second = text.pick(BAND_FLOW_TEXT[self._flow_key(band.favorable_years, band.caution_years)], ctx.seed, f"band{band.decade}")
        kind = next((k for k in ("clash", "combination", "friction") if k in kinds), None)
        third = text.pick(LUCK_INTERACTION_TEXT[kind], ctx.seed, f"band{band.decade}{kind}") if kind else GROUP_ADVICE[advice_group]
        return AgeBandReading(decade=band.decade, available=True, lines=[first, second, third])

    @staticmethod
    def _dominant_luck(ctx: ReadingContext, band: AgeBand) -> LuckPillar | None:
        if band.dominant_cycle_order == 0:
            return None
        cycle = next((c for c in ctx.analysis.major_luck.cycles if c.order == band.dominant_cycle_order), None)
        return cycle.luck if cycle else None

    @staticmethod
    def _flow_key(favorable: float, caution: float) -> str:
        if favorable >= STRONG_FLOW_YEARS and favorable > caution:
            return "strong_good"
        if caution >= STRONG_FLOW_YEARS and caution > favorable:
            return "strong_caution"
        if favorable > caution:
            return "good"
        if caution > favorable:
            return "caution"
        return "even"

    # ---------- 올해·내년 ----------

    def years(self, ctx: ReadingContext) -> list[YearReading]:
        return [self._year(ctx, annual) for annual in ctx.analysis.annual_luck]

    def _year(self, ctx: ReadingContext, annual: AnnualLuck) -> YearReading:
        text = ReadingTextHelper()
        luck = annual.luck
        stem_god, branch_god = luck.stem_ten_god, luck.branch_ten_god
        name = f"{luck.pillar.name}({luck.pillar.stem_hanja}{luck.pillar.branch_hanja})"
        summary = (
            f"{annual.year}년은 {name}의 해예요. {stem_god.name}의 기운이 들어와 {TEN_GOD_LUCK[stem_god.code].theme}. "
            + YEAR_ROLE_TEXT[luck.element_roles.get("stem", "neutral")]
        )
        seed_key = f"year{annual.year}"

        # 합·충·마찰은 종류마다 한 줄만, 자리는 모두 모아 씁니다(같은 문장이 반복되지 않게).
        places: dict[str, list[str]] = {"combination": [], "clash": [], "friction": []}
        for item in luck.interactions:
            kind = INTERACTION_KINDS.get(item.category)
            if kind:
                places[kind] += [POSITION_MEANING[p] for p in NATAL_POSITIONS if p in item.positions]

        def place_text(kind: str) -> str:
            return ", ".join(dict.fromkeys(places[kind]))

        stem_luck, branch_luck = TEN_GOD_LUCK[stem_god.code], TEN_GOD_LUCK[branch_god.code]
        good = [text.pick(stem_luck.good, ctx.seed, seed_key + "good_stem")]
        if branch_god.code != stem_god.code:
            good.append(text.pick(branch_luck.good, ctx.seed, seed_key + "good_branch"))
        if places["combination"]:
            good.append(YEAR_INTERACTION_GOOD.format(place=place_text("combination")))

        caution = []
        if places["clash"]:
            caution.append(YEAR_INTERACTION_CAUTION.format(place=place_text("clash")))
        if branch_god.code != stem_god.code and luck.element_roles.get("branch") == "unfavorable":
            caution.append(text.pick(branch_luck.caution, ctx.seed, seed_key + "caution_branch"))
        caution.append(text.pick(stem_luck.caution, ctx.seed, seed_key + "caution_stem"))
        if places["friction"]:
            caution.append(YEAR_FRICTION_CAUTION.format(place=place_text("friction")))

        good = self._unique(good)[:MAX_YEAR_ITEMS]
        caution = self._unique(caution)[:MAX_YEAR_ITEMS]
        if len(good) < MIN_YEAR_ITEMS:
            good.append(YEAR_FALLBACK_GOOD)
        if len(caution) < MIN_YEAR_ITEMS:
            caution.append(YEAR_FALLBACK_CAUTION)
        return YearReading(year=annual.year, summary=summary, good_news=good, cautions=caution)

    # ---------- 월별 ----------

    def months(self, ctx: ReadingContext) -> list[MonthReading]:
        return [
            self._month(month)
            for year in sorted(ctx.analysis.monthly_luck)
            for month in ctx.analysis.monthly_luck[year]
        ]

    def _month(self, month: MonthlyLuck) -> MonthReading:
        luck = month.luck
        roles = list(luck.element_roles.values())
        good = sum(role in GOOD_ROLES for role in roles)
        bad = sum(role == "unfavorable" for role in roles)
        kinds = self._kinds(luck.interactions)

        parts = [f"{luck.pillar.name}월, {TEN_GOD_LUCK[luck.stem_ten_god.code].month}"]
        if good > bad:
            parts.append(MONTH_ROLE_TEXT["good"])
        elif bad > good:
            parts.append(MONTH_ROLE_TEXT["caution"])
        elif good:
            parts.append(MONTH_ROLE_TEXT["mixed"])
        if "clash" in kinds:
            parts.append(MONTH_CLASH_TEXT)
        elif "combination" in kinds:
            parts.append(MONTH_COMBINATION_TEXT)

        # 도움(용신·희신) 글자 수 - 조심(기신) 글자 수 - 원국 충(1) 로 달의 표시를 정합니다.
        score = good - bad - (1 if "clash" in kinds else 0)
        tone: ReadingTone = "positive" if score > 0 else "caution" if score < 0 else "neutral"
        return MonthReading(saju_year=month.saju_year, order=month.order, tone=tone, text=" ".join(parts))

    # ---------- 공통 ----------

    @staticmethod
    def _kinds(interactions: list[Interaction]) -> list[str]:
        return [INTERACTION_KINDS[i.category] for i in interactions if i.category in INTERACTION_KINDS and any(p in NATAL_POSITIONS for p in i.positions)]

    @staticmethod
    def _unique(items: list[str]) -> list[str]:
        return list(dict.fromkeys(items))
