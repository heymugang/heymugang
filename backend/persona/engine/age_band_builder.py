"""10대~90대 연령대별 기초 데이터(docs/saju-analysis-rules.md 9장).

- 나이는 만 나이. 연령대 d 는 만 d세 생일 ~ 만 d+10세 생일 전날입니다.
- 대운 시작 전 기간(출생 ~ 대운 시작일)은 월주가 주관하는 것으로 보고 order 0 으로 표시합니다.
- favorable_years / caution_years: 겹치는 기간마다 대운 천간·지지 두 글자 중 행운(주의) 오행 글자 비율 × 겹친 햇수.
- coverage_complete: 연령대 기간 전체가 대운 기간으로 덮였는지. false 면 화면에서 값 대신 '계산 범위 밖'으로 표시해야 합니다.
- annual_pillars 는 60갑자 산술로만 만들어 음력표(1900~2050)·절기 범위와 무관하게 만 99세까지 계산됩니다.
"""

from datetime import date, timedelta

from .element_table import ELEMENTS, ElementTable
from .ganji_table import GanjiTable
from .luck_cycle_calculator import LuckCycleCalculator
from .manseryeok_types import Pillar
from .saju_analysis_types import AgeBand, AgeBandCycleOverlap, MajorLuck, UsefulGodAnalysis

DECADES = (10, 20, 30, 40, 50, 60, 70, 80, 90)
YEAR_DAYS = 365.2422


class AgeBandBuilder:

    def __init__(self):
        pass

    def build(
        self, birth: date, month_pillar: Pillar, major_luck: MajorLuck, useful: UsefulGodAnalysis, today: date | None
    ) -> list[AgeBand]:
        periods: list[tuple[int, Pillar, date, date]] = []
        if major_luck.start_date > birth:
            periods.append((0, month_pillar, birth, major_luck.start_date - timedelta(days=1)))
        periods.extend((c.order, c.luck.pillar, c.start_date, c.end_date) for c in major_luck.cycles)

        bands = []
        for decade in DECADES:
            start = LuckCycleCalculator.add_years(birth, decade)
            end = LuckCycleCalculator.add_years(birth, decade + 10) - timedelta(days=1)
            overlaps = []
            weights = dict.fromkeys(ELEMENTS, 0.0)
            favorable = caution = 0.0
            covered_days = 0
            for order, pillar, p_start, p_end in periods:
                days = (min(end, p_end) - max(start, p_start)).days + 1
                if days <= 0:
                    continue
                covered_days += days
                years = days / YEAR_DAYS
                overlaps.append(AgeBandCycleOverlap(order, pillar.name, round(years, 2)))
                characters = [
                    ELEMENTS[ElementTable.stem_element(pillar.index % 10)],
                    ELEMENTS[ElementTable.branch_element(pillar.index % 12)],
                ]
                for element in characters:
                    weights[element] += years
                favorable += years * sum(e in useful.lucky_elements for e in characters) / 2
                caution += years * sum(e in useful.caution_elements for e in characters) / 2
            bands.append(
                AgeBand(
                    decade=decade,
                    age_from=decade,
                    age_to=decade + 9,
                    date_from=start,
                    date_to=end,
                    timeline=self._timeline(start, end, today),
                    major_luck_overlaps=overlaps,
                    dominant_cycle_order=max(overlaps, key=lambda o: o.overlap_years).order,
                    annual_pillars={y: GanjiTable.pillar((y - 4) % 60).name for y in range(start.year, end.year + 1)},
                    element_weights={e: round(w, 2) for e, w in weights.items()},
                    favorable_years=round(favorable, 2),
                    coverage_complete=covered_days == (end - start).days + 1,
                    caution_years=round(caution, 2),
                )
            )
        return bands

    @staticmethod
    def _timeline(start: date, end: date, today: date | None) -> str:
        if today is None:
            return "unknown"
        if today < start:
            return "future"
        if today > end:
            return "past"
        return "current"
