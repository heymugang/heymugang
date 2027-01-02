"""대운·세운·월운(docs/saju-analysis-rules.md 8장).

대운
- 방향: 연간이 양간이고 남자, 또는 음간이고 여자면 순행(forward), 그 밖에는 역행(backward).
- 대운수: 순행은 출생 → 다음 절, 역행은 직전 절 → 출생까지의 일수 ÷ 3 (3일 = 1년).
  start_age = 반올림한 값(최소 1, 만 나이), start_date = 출생일 + (일수 ÷ 3)년의 정확한 날짜.
- 기둥: 월주에서 순행은 +1, 역행은 −1 씩. 만 99세가 든 대운과 만 100세 생일 전에 시작하는 대운까지 만듭니다.
- 60갑자 산술이라 음력표 범위(1900~2050)와 무관합니다. 절기 계산 범위(1860~2150)만 필요합니다.
세운: 그해 입춘 ~ 다음 해 입춘. 간지 = (연도 − 4) mod 60. 만 나이 = 연도 − 출생 연도(그해 생일 이후).
월운: 사주 연도 Y 의 입춘부터 12개 절(입춘 … 대설, 다음 해 소한)마다. 월간은 五虎遁.
"""

import math
from datetime import date, datetime, time, timedelta, timezone

from .birth_time_normalizer import KOREA_TZ
from .element_table import ELEMENTS, ElementTable
from .ganji_table import GanjiTable
from .interaction_detector import InteractionDetector, Position
from .manseryeok_types import ManseryeokInputError, ManseryeokResult
from .pillar_calculator import PillarCalculator
from .saju_analysis_types import (
    AnnualLuck,
    Gender,
    LuckPillar,
    MajorLuck,
    MajorLuckCycle,
    MonthlyLuck,
    UsefulGodAnalysis,
)
from .solar_term_calculator import SolarTermCalculator
from .ten_god_calculator import TenGodCalculator
from .twelve_stage_calculator import TwelveStageCalculator

TROPICAL_YEAR_DAYS = 365.2422
MAX_AGE = 99
COVER_UNTIL_AGE = 100  # 90대 연령대(만 99세 생일 다음 해 생일 전날까지)를 빈틈없이 덮습니다.
IPCHUN_INDEX = 2


class LuckCycleCalculator:

    def __init__(self):
        self.terms = SolarTermCalculator()
        self.interactions = InteractionDetector()

    # ---------- 공통 ----------

    def luck_pillar(self, index: int, key: str, day_stem: int, natal: list[Position], useful: UsefulGodAnalysis) -> LuckPillar:
        pillar = GanjiTable.pillar(index)
        stem, branch = pillar.index % 10, pillar.index % 12
        return LuckPillar(
            pillar=pillar,
            stem_ten_god=TenGodCalculator.for_stem(day_stem, stem),
            branch_ten_god=TenGodCalculator.for_branch(day_stem, branch),
            twelve_stage=TwelveStageCalculator.stage(day_stem, branch),
            interactions=self.interactions.detect_with_external(key, (stem, branch), natal),
            element_roles={
                "stem": self.element_role(ELEMENTS[ElementTable.stem_element(stem)], useful),
                "branch": self.element_role(ELEMENTS[ElementTable.branch_element(branch)], useful),
            },
        )

    @staticmethod
    def element_role(element: str, useful: UsefulGodAnalysis) -> str:
        if useful.lucky_elements and element == useful.lucky_elements[0]:
            return "useful"
        if element in useful.lucky_elements[1:]:
            return "favorable"
        if element in useful.caution_elements:
            return "unfavorable"
        return "neutral"

    @staticmethod
    def birth_instant(result: ManseryeokResult) -> datetime:
        if result.moment is not None:
            return result.moment.utc_datetime
        return datetime.combine(result.solar_date, time(12), tzinfo=KOREA_TZ).astimezone(timezone.utc)

    @staticmethod
    def add_years(day: date, years: int) -> date:
        try:
            return day.replace(year=day.year + years)
        except ValueError:  # 2월 29일 → 2월 28일
            return day.replace(year=day.year + years, day=28)

    def _terms(self, year: int):
        try:
            return self.terms.terms_for_year(year)
        except ManseryeokInputError:
            raise ManseryeokInputError(
                "luck_out_of_range", f"{year}년 절기는 계산 지원 범위(1860~2150년) 밖이라 운을 계산할 수 없습니다."
            ) from None

    # ---------- 대운 ----------

    def major_luck(
        self, result: ManseryeokResult, gender: Gender, natal: list[Position], useful: UsefulGodAnalysis
    ) -> MajorLuck:
        year_stem = result.pillars.year.index % 10
        forward = (year_stem % 2 == 0) == (gender == "male")
        instant = self.birth_instant(result)
        if forward:
            days = (result.next_jeol.instant_utc - instant).total_seconds() / 86400
        else:
            days = (instant - result.previous_jeol.instant_utc).total_seconds() / 86400
        precise = days / 3
        start_age = max(1, math.floor(precise + 0.5))
        start_date = result.solar_date + timedelta(days=precise * TROPICAL_YEAR_DAYS)
        day_stem = result.pillars.day.index % 10
        sign = 1 if forward else -1
        cycles = []
        order = 1
        cover_until = self.add_years(result.solar_date, COVER_UNTIL_AGE)
        # 만 99세가 든 대운까지, 그리고 만 100세 생일 전에 시작하는 대운까지 만듭니다(대운수 반올림으로 생기는 빈틈 방지).
        while start_age + 10 * (order - 1) <= MAX_AGE or self.add_years(start_date, 10 * (order - 1)) < cover_until:
            cycle_start = self.add_years(start_date, 10 * (order - 1))
            cycle_end = self.add_years(start_date, 10 * order) - timedelta(days=1)
            age = start_age + 10 * (order - 1)
            cycles.append(
                MajorLuckCycle(
                    order=order,
                    start_age=age,
                    end_age=age + 9,
                    start_date=cycle_start,
                    end_date=cycle_end,
                    luck=self.luck_pillar(result.pillars.month.index + sign * order, "major_luck", day_stem, natal, useful),
                )
            )
            order += 1
        return MajorLuck(
            direction="forward" if forward else "backward",
            days_to_jeol=round(days, 4),
            start_age=start_age,
            start_age_precise=round(precise, 4),
            start_date=start_date,
            start_age_approximate=result.moment is None,
            cycles=cycles,
        )

    # ---------- 세운·월운 ----------

    def saju_year_of(self, day: date) -> int:
        instant = datetime.combine(day, time(12), tzinfo=KOREA_TZ).astimezone(timezone.utc)
        ipchun = self._terms(day.year)[IPCHUN_INDEX].instant_utc
        return day.year if instant >= ipchun else day.year - 1

    def annual_luck(
        self, year: int, result: ManseryeokResult, natal: list[Position], useful: UsefulGodAnalysis
    ) -> AnnualLuck:
        if year < result.solar_date.year:
            raise ManseryeokInputError("before_birth", "출생 이전 연도의 세운은 계산하지 않습니다.")
        starts = self._terms(year)[IPCHUN_INDEX].instant_utc
        ends = self._terms(year + 1)[IPCHUN_INDEX].instant_utc
        return AnnualLuck(
            year=year,
            age=year - result.solar_date.year,
            starts_at=starts,
            ends_at=ends,
            luck=self.luck_pillar((year - 4) % 60, "annual_luck", result.pillars.day.index % 10, natal, useful),
        )

    def monthly_luck(
        self, saju_year: int, result: ManseryeokResult, natal: list[Position], useful: UsefulGodAnalysis
    ) -> list[MonthlyLuck]:
        this_year = self._terms(saju_year)
        next_year = self._terms(saju_year + 1)
        jeols = [t for t in this_year if t.is_jeol and t.index >= IPCHUN_INDEX] + [next_year[0]]
        ends = [t.instant_utc for t in jeols[1:]] + [next_year[IPCHUN_INDEX].instant_utc]
        day_stem = result.pillars.day.index % 10
        months = []
        for order, (jeol, end) in enumerate(zip(jeols, ends), start=1):
            pillar = PillarCalculator.month_pillar(saju_year, jeol)
            months.append(
                MonthlyLuck(
                    saju_year=saju_year,
                    order=order,
                    jeol_name=jeol.name,
                    starts_at=jeol.instant_utc,
                    ends_at=end,
                    luck=self.luck_pillar(pillar.index, "monthly_luck", day_stem, natal, useful),
                )
            )
        return months
