"""자시 unified 날짜 변경 기준(docs/saju-manseryeok-rules.md 4.1)과 출생 시간 미상 시 시주 미생성 검증."""

from datetime import date, time

import pytest

from persona.engine.manseryeok_calculator import ManseryeokCalculator
from persona.engine.manseryeok_types import ManseryeokInput
from persona.engine.pillar_calculator import PillarCalculator
from persona.engine.saju_analyzer import SajuAnalyzer


@pytest.fixture(scope="module")
def engine():
    return ManseryeokCalculator()


def calc(engine, y, m, d, t=None, rule="unified"):
    return engine.calculate(ManseryeokInput("solar", y, m, d, birth_time=t, zi_hour_rule=rule))


@pytest.mark.parametrize(
    ("birth", "clock", "pillar_day"),
    [
        ((2024, 3, 10), time(22, 59, 59), date(2024, 3, 10)),
        ((2024, 3, 10), time(23, 0, 0), date(2024, 3, 11)),
        ((2024, 3, 10), time(23, 59, 59), date(2024, 3, 11)),
        ((2024, 3, 11), time(0, 0, 0), date(2024, 3, 11)),
        ((2024, 3, 11), time(0, 59, 59), date(2024, 3, 11)),
        ((1999, 12, 31), time(23, 30), date(2000, 1, 1)),
        ((2024, 2, 28), time(23, 30), date(2024, 2, 29)),
        ((2024, 2, 29), time(23, 30), date(2024, 3, 1)),
        ((2023, 2, 28), time(23, 30), date(2023, 3, 1)),
    ],
)
def test_unified_date_change_boundary(engine, birth, clock, pillar_day):
    result = calc(engine, *birth, clock)
    assert result.pillar_day_date == pillar_day
    assert result.pillars.day.index == PillarCalculator.day_pillar(pillar_day).index


def test_hour_pillar_at_boundary(engine):
    before = calc(engine, 2024, 3, 10, time(22, 59, 59))
    after = calc(engine, 2024, 3, 10, time(23, 0, 0))
    assert before.pillars.hour.branch == "해" and after.pillars.hour.branch == "자"
    next_day_stem = PillarCalculator.day_pillar(date(2024, 3, 11)).index % 10
    assert after.pillars.hour.index == PillarCalculator.hour_pillar(next_day_stem, 0).index


def test_split_rule_keeps_day_but_same_hour_pillar(engine):
    unified = calc(engine, 2024, 3, 10, time(23, 30))
    split = calc(engine, 2024, 3, 10, time(23, 30), rule="split")
    assert split.pillar_day_date == date(2024, 3, 10)
    assert unified.pillar_day_date == date(2024, 3, 11)
    assert split.pillars.hour.index == unified.pillars.hour.index


def test_year_and_month_do_not_follow_day_change(engine):
    result = calc(engine, 1999, 12, 31, time(23, 30))
    assert result.pillar_day_date == date(2000, 1, 1)
    assert (result.pillars.year.name, result.pillars.month.name) == ("기묘", "병자")


def test_dst_uses_standard_time(engine):
    # 1987-07-01 23:30 KDT = 표준시 22:30 → 날짜 변경 없음, 해시
    result = calc(engine, 1987, 7, 1, time(23, 30))
    assert result.pillar_day_date == date(1987, 7, 1)
    assert result.pillars.hour.branch == "해"
    # 1987-07-02 00:30 KDT = 표준시 07-01 23:30 → unified 로 07-02 일주, 자시
    result = calc(engine, 1987, 7, 2, time(0, 30))
    assert result.pillar_day_date == date(1987, 7, 2)
    assert result.pillars.hour.branch == "자"


def test_unknown_time_never_creates_hour_pillar(engine):
    result = calc(engine, 2024, 3, 10)
    assert result.hour_known is False and result.pillars.hour is None
    assert result.pillar_day_date == date(2024, 3, 10)
    analysis = SajuAnalyzer().analyze(result, "male", today=date(2027, 1, 2))
    assert [p.key for p in analysis.pillars] == ["year", "month", "day"]
    assert analysis.elements.character_count == 6
    assert all("hour" not in i.positions for i in analysis.interactions)
    assert all("hour" not in s.positions for s in analysis.sinsal + analysis.nobles)
    assert analysis.strength.hour_known is False
