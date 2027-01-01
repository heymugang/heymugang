"""대운·세운·월운·연령대 테스트. 음력표 범위(1900~2050)를 넘는 미래 운(만 99세까지) 검증 포함."""

from datetime import date, time, timedelta

import pytest

from persona.engine.birth_time_normalizer import KOREA_TZ
from persona.engine.luck_cycle_calculator import LuckCycleCalculator
from persona.engine.manseryeok_calculator import ManseryeokCalculator
from persona.engine.manseryeok_types import ManseryeokInput, ManseryeokInputError
from persona.engine.saju_analyzer import SajuAnalyzer
from persona.engine.solar_term_calculator import SolarTermCalculator

TODAY = date(2027, 1, 2)


@pytest.fixture(scope="module")
def engine():
    return ManseryeokCalculator()


@pytest.fixture(scope="module")
def analyzer():
    return SajuAnalyzer()


def analyze(engine, analyzer, y, m, d, t=None, gender="female", today=TODAY):
    result = engine.calculate(ManseryeokInput("solar", y, m, d, birth_time=t))
    return result, analyzer.analyze(result, gender, today)


# ---------- 대운 ----------

@pytest.mark.parametrize(
    ("year", "gender", "direction"),
    [(1990, "male", "forward"), (1990, "female", "backward"), (1991, "male", "backward"), (1991, "female", "forward")],
)
def test_major_luck_direction(engine, analyzer, year, gender, direction):
    _, analysis = analyze(engine, analyzer, year, 6, 15, time(12), gender)  # 1990 경오(양), 1991 신미(음)
    assert analysis.major_luck.direction == direction


def test_major_luck_start_age_and_cycles(engine, analyzer):
    result, analysis = analyze(engine, analyzer, 1990, 5, 15, time(14, 30))
    major = analysis.major_luck
    days = (result.moment.utc_datetime - result.previous_jeol.instant_utc).total_seconds() / 86400
    assert result.previous_jeol.name == "입하"
    assert major.days_to_jeol == pytest.approx(days, abs=1e-3)
    assert major.start_age == int(days / 3 + 0.5) == 3
    assert major.start_date == result.solar_date + timedelta(days=days / 3 * 365.2422)
    month_index = result.pillars.month.index
    for order, cycle in enumerate(major.cycles, start=1):
        assert cycle.luck.pillar.index == (month_index - order) % 60
        assert cycle.start_age == 3 + 10 * (order - 1) and cycle.end_age == cycle.start_age + 9
    for a, b in zip(major.cycles, major.cycles[1:]):
        assert a.end_date + timedelta(days=1) == b.start_date
    assert major.cycles[-1].start_age <= 99 <= major.cycles[-1].end_age
    assert [c.luck.pillar.name for c in major.cycles[:3]] == ["경진", "기묘", "무인"]


def test_start_age_minimum_is_one(engine, analyzer):
    ipha = next(t for t in SolarTermCalculator().terms_for_year(1990) if t.name == "입하")
    local = (ipha.instant_utc + timedelta(minutes=5)).astimezone(KOREA_TZ)
    _, analysis = analyze(engine, analyzer, local.year, local.month, local.day, local.time().replace(tzinfo=None))
    assert analysis.major_luck.direction == "backward"
    assert analysis.major_luck.days_to_jeol < 0.01 and analysis.major_luck.start_age == 1


def test_unknown_hour_major_luck_is_approximate_without_hour_pillar(engine, analyzer):
    result, analysis = analyze(engine, analyzer, 1990, 5, 15)
    assert result.pillars.hour is None
    assert analysis.major_luck.start_age_approximate is True
    assert [p.key for p in analysis.pillars] == ["year", "month", "day"]
    assert any(n.startswith("hour_unknown") for n in analysis.notes)


# ---------- 세운·월운 ----------

def test_annual_luck_this_and_next_year(engine, analyzer):
    _, analysis = analyze(engine, analyzer, 1990, 5, 15, time(14, 30))
    assert [(a.year, a.luck.pillar.name, a.age) for a in analysis.annual_luck] == [(2027, "정미", 37), (2028, "무신", 38)]
    ipchun_2027 = SolarTermCalculator().terms_for_year(2027)[2].instant_utc
    assert analysis.annual_luck[0].starts_at == ipchun_2027
    assert analysis.annual_luck[0].ends_at == analysis.annual_luck[1].starts_at
    assert analysis.current_saju_year == 2026  # 2027-01-02 은 입춘 전


def test_current_saju_year_after_ipchun(analyzer):
    assert analyzer.luck.saju_year_of(date(2027, 2, 10)) == 2027
    assert analyzer.luck.saju_year_of(date(2027, 1, 2)) == 2026


def test_monthly_luck_is_continuous(engine, analyzer):
    _, analysis = analyze(engine, analyzer, 1990, 5, 15, time(14, 30))
    months = analysis.monthly_luck[2027]
    assert len(months) == 12
    assert [m.jeol_name for m in months][0] == "입춘" and months[-1].jeol_name == "소한"
    assert [m.luck.pillar.name for m in months][:3] == ["임인", "계묘", "갑진"]
    for a, b in zip(months, months[1:]):
        assert a.ends_at == b.starts_at
        assert b.luck.pillar.index == (a.luck.pillar.index + 1) % 60
    assert months[-1].ends_at == SolarTermCalculator().terms_for_year(2028)[2].instant_utc


def test_annual_luck_before_birth_is_rejected(engine):
    result = engine.calculate(ManseryeokInput("solar", 2000, 5, 1, birth_time=time(9)))
    analysis = SajuAnalyzer().analyze(result, "male")
    with pytest.raises(ManseryeokInputError) as error:
        LuckCycleCalculator().annual_luck(1999, result, [], analysis.useful_god)
    assert error.value.code == "before_birth"


def test_no_today_means_no_annual_or_monthly(engine, analyzer):
    _, analysis = analyze(engine, analyzer, 1990, 5, 15, time(14, 30), today=None)
    assert analysis.annual_luck == [] and analysis.monthly_luck == {} and analysis.current_saju_year is None
    assert {b.timeline for b in analysis.age_bands} == {"unknown"}


# ---------- 지원 범위 밖 미래 운 ----------

def test_birth_at_end_of_lunar_table_covers_age_99(engine, analyzer):
    result, analysis = analyze(engine, analyzer, 2050, 12, 31, time(12), today=None)
    cycles = analysis.major_luck.cycles
    assert cycles[-1].start_age <= 99 <= cycles[-1].end_age
    assert cycles[-1].end_date.year >= 2150  # 음력표(2050) 밖이지만 60갑자 산술이라 계산됨
    ninety = analysis.age_bands[-1]
    assert ninety.decade == 90 and ninety.date_to == date(2150, 12, 30)
    assert 2150 in ninety.annual_pillars and ninety.annual_pillars[2150] == "경술"

    luck = LuckCycleCalculator()
    natal = [("year", result.pillars.year.index % 10, result.pillars.year.index % 12)]
    assert luck.annual_luck(2149, result, natal, analysis.useful_god).luck.pillar.name == "기유"
    assert len(luck.monthly_luck(2149, result, natal, analysis.useful_god)) == 12
    for call in (luck.annual_luck, luck.monthly_luck):
        with pytest.raises(ManseryeokInputError) as error:
            call(2150, result, natal, analysis.useful_god)
        assert error.value.code == "luck_out_of_range"


def test_birth_today_future_bands(engine, analyzer):
    _, analysis = analyze(engine, analyzer, 2027, 1, 2, time(8), today=TODAY)
    assert analysis.age_bands[0].timeline == "future"
    assert analysis.age_bands[-1].date_to == date(2127, 1, 1)
    assert analysis.annual_luck[0].age == 0


def test_birth_at_start_of_table(engine, analyzer):
    _, analysis = analyze(engine, analyzer, 1900, 1, 1, time(12), gender="male")
    assert {b.timeline for b in analysis.age_bands} == {"past"}
    assert analysis.major_luck.cycles[-1].end_age >= 99


# ---------- 연령대 ----------

def test_age_bands_structure(engine, analyzer):
    _, analysis = analyze(engine, analyzer, 1990, 5, 15, time(14, 30))
    bands = analysis.age_bands
    assert [b.decade for b in bands] == [10, 20, 30, 40, 50, 60, 70, 80, 90]
    assert [b.timeline for b in bands][:4] == ["past", "past", "current", "future"]
    for a, b in zip(bands, bands[1:]):
        assert a.date_to + timedelta(days=1) == b.date_from
    for band in bands:
        assert sum(o.overlap_years for o in band.major_luck_overlaps) == pytest.approx(10, abs=0.02)
        assert band.dominant_cycle_order == max(band.major_luck_overlaps, key=lambda o: o.overlap_years).order
        assert sum(band.element_weights.values()) == pytest.approx(20, abs=0.05)  # 두 글자 × 10년
        assert 0 <= band.favorable_years <= 10 and 0 <= band.caution_years <= 10
    assert bands[0].age_from == 10 and bands[0].date_from == date(2000, 5, 15)


def test_pre_luck_period_is_order_zero(engine, analyzer):
    # 소서 직후 출생 순행(1990 경오년 남자)은 다음 절(입추)까지 31일 이상이라 대운 시작이 10세 이후입니다.
    soseo = next(t for t in SolarTermCalculator().terms_for_year(1990) if t.name == "소서")
    local = (soseo.instant_utc + timedelta(hours=1)).astimezone(KOREA_TZ)
    result, analysis = analyze(engine, analyzer, local.year, local.month, local.day, local.time().replace(tzinfo=None), "male")
    assert analysis.major_luck.direction == "forward" and analysis.major_luck.start_age_precise > 10
    first = analysis.age_bands[0].major_luck_overlaps[0]
    assert first.order == 0 and first.pillar_name == result.pillars.month.name


@pytest.mark.parametrize(("birth", "gender"), [((1990, 2, 3), "male"), ((1990, 10, 10), "male"), ((1990, 11, 6), "female")])
def test_nineties_band_is_fully_covered_when_start_age_rounds_up(engine, analyzer, birth, gender):
    # 대운수가 9.5~9.99 년이라 10 으로 반올림되는 예: 예전에는 90대 마지막 약 0.4년이 대운 없이 비었습니다.
    _, analysis = analyze(engine, analyzer, *birth, time(12), gender, today=None)
    assert 9.5 <= analysis.major_luck.start_age_precise < 10
    ninety = analysis.age_bands[-1]
    assert ninety.coverage_complete
    assert sum(o.overlap_years for o in ninety.major_luck_overlaps) == pytest.approx(10, abs=0.02)
    assert analysis.major_luck.cycles[-1].end_date >= ninety.date_to


def test_every_band_is_covered_for_a_full_year_of_births(engine, analyzer):
    day = date(1990, 1, 1)
    while day.year == 1990:
        for gender in ("female", "male"):
            _, analysis = analyze(engine, analyzer, day.year, day.month, day.day, time(12), gender, today=None)
            assert all(band.coverage_complete for band in analysis.age_bands), (day, gender)
        day += timedelta(days=1)
