"""사주 4주(연·월·일·시) 계산. 규칙 문서: docs/saju-manseryeok-rules.md

- 연주: 입춘 '순간' 기준. 입춘 전 출생은 전년도 간지(60갑자 인덱스 = (연도 - 4) mod 60, 1984 = 갑자).
- 월주: 직전 '절'(입춘·경칩·청명·입하·망종·소서·입추·백로·한로·입동·대설·소한) 순간 기준. 월간은 연간에서 정함(五虎遁).
- 일주: 일주 기준 날짜의 율리우스 적일(JDN)로 계산. (JDN + 49) mod 60, 1900-01-01(JDN 2415021) = 갑술.
- 시주: 당시 표준시(서머타임 제외)의 2시간 단위 지지(자 23:00~00:59 …), 시간은 일간에서 정함(五鼠遁).
"""

from datetime import date, datetime

from .ganji_table import GanjiTable
from .manseryeok_types import Pillar, SolarTerm

JDN_OFFSET = 1721425  # date.toordinal() + JDN_OFFSET = 율리우스 적일(정오 기준)
DAY_PILLAR_OFFSET = 49
JEOL_TO_MONTH_BRANCH = {
    # 절(TERM 인덱스) → 월지 인덱스(인=2 …)
    2: 2, 4: 3, 6: 4, 8: 5, 10: 6, 12: 7, 14: 8, 16: 9, 18: 10, 20: 11, 22: 0, 0: 1,
}


class PillarCalculator:

    def __init__(self):
        pass

    @staticmethod
    def year_pillar(saju_year: int) -> Pillar:
        return GanjiTable.pillar((saju_year - 4) % 60)

    @staticmethod
    def saju_year(instant_utc: datetime, ipchun_utc: datetime) -> int:
        """입춘(같은 양력 연도) 순간 이전이면 전년도를 사주 연도로 봅니다. instant 와 ipchun 은 UTC aware."""
        year = ipchun_utc.year
        return year if instant_utc >= ipchun_utc else year - 1

    @staticmethod
    def month_pillar(saju_year: int, previous_jeol: SolarTerm) -> Pillar:
        branch = JEOL_TO_MONTH_BRANCH[previous_jeol.index]
        year_stem = (saju_year - 4) % 10
        first_month_stem = (year_stem % 5) * 2 + 2  # 인월 천간: 갑·기년 병인, 을·경년 무인 …
        offset = (branch - 2) % 12  # 인월부터 몇 번째 달인지
        stem = (first_month_stem + offset) % 10
        return GanjiTable.pillar(GanjiTable.sexagenary_index(stem, branch))

    @staticmethod
    def day_pillar(day: date) -> Pillar:
        return GanjiTable.pillar((day.toordinal() + JDN_OFFSET + DAY_PILLAR_OFFSET) % 60)

    @staticmethod
    def hour_branch(standard_hour: int) -> int:
        """표준시 시(0~23) → 시지 인덱스. 23시·0시 = 자(0), 1·2시 = 축(1) …"""
        return ((standard_hour + 1) // 2) % 12

    @staticmethod
    def hour_pillar(day_stem_index: int, branch_index: int) -> Pillar:
        first_hour_stem = (day_stem_index % 5) * 2  # 자시 천간: 갑·기일 갑자, 을·경일 병자 …
        stem = (first_hour_stem + branch_index) % 10
        return GanjiTable.pillar(GanjiTable.sexagenary_index(stem, branch_index))
