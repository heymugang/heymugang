"""만세력 통합 테스트: 입춘·절입 경계, 자시(통자시·야자시) 경계, 서머타임·역사적 표준시, 시간 미상, 음력 입력, 입력 오류."""

from datetime import date, datetime, time, timedelta

import pytest

from persona.engine.birth_time_normalizer import KOREA_TZ
from persona.engine.manseryeok_calculator import ManseryeokCalculator
from persona.engine.manseryeok_types import ManseryeokInput, ManseryeokInputError
from persona.engine.pillar_calculator import PillarCalculator
from persona.engine.solar_term_calculator import SolarTermCalculator


@pytest.fixture(scope="module")
def engine():
    return ManseryeokCalculator()


def solar(y, m, d, t=None, rule="unified"):
    return ManseryeokInput("solar", y, m, d, birth_time=t, zi_hour_rule=rule)


def codes(result):
    return {w.code for w in result.warnings}


def names(result):
    p = result.pillars
    return (p.year.name, p.month.name, p.day.name, p.hour.name if p.hour else None)


def local_term(year, name):
    term = next(t for t in SolarTermCalculator().terms_for_year(year) if t.name == name)
    return term.instant_utc.astimezone(KOREA_TZ).replace(tzinfo=None)


# ---------- 입춘·절입 경계 ----------

def test_ipchun_boundary_changes_year_and_month(engine):
    ipchun = local_term(2024, "입춘")  # 2024-02-04 17:27 KST 무렵
    before = ipchun - timedelta(minutes=1)
    after = ipchun + timedelta(minutes=1)
    r1 = engine.calculate(solar(before.year, before.month, before.day, before.time()))
    r2 = engine.calculate(solar(after.year, after.month, after.day, after.time()))
    assert (r1.pillars.year.name, r1.pillars.month.name) == ("계묘", "을축")
    assert (r2.pillars.year.name, r2.pillars.month.name) == ("갑진", "병인")
    assert "near_solar_term_boundary" in codes(r1) and "near_solar_term_boundary" in codes(r2)
    assert r2.previous_jeol.name == "입춘" and r2.next_jeol.name == "경칩"


def test_gyeongchip_boundary_changes_month_only(engine):
    gyeongchip = local_term(2024, "경칩")
    before = gyeongchip - timedelta(minutes=1)
    after = gyeongchip + timedelta(minutes=1)
    r1 = engine.calculate(solar(before.year, before.month, before.day, before.time()))
    r2 = engine.calculate(solar(after.year, after.month, after.day, after.time()))
    assert (r1.pillars.year.name, r1.pillars.month.name) == ("갑진", "병인")
    assert (r2.pillars.year.name, r2.pillars.month.name) == ("갑진", "정묘")


def test_january_before_ipchun_belongs_to_previous_year(engine):
    result = engine.calculate(solar(2027, 1, 2, time(9, 0)))
    assert result.pillars.year.name == "병오"  # 2027 정미년은 입춘부터
    assert result.pillars.month.name == "경자"  # 소한(1월 5~6일) 전이라 병오년 자월


# ---------- 자시·날짜 변경 경계 ----------

ZI_CASES = [
    # 표준시, unified 일주 날짜, split 일주 날짜, 시주 기준 날짜(시간 계산용)
    (time(22, 59), date(2024, 5, 10), date(2024, 5, 10), date(2024, 5, 10)),
    (time(23, 0), date(2024, 5, 11), date(2024, 5, 10), date(2024, 5, 11)),
    (time(23, 30), date(2024, 5, 11), date(2024, 5, 10), date(2024, 5, 11)),
    (time(23, 59), date(2024, 5, 11), date(2024, 5, 10), date(2024, 5, 11)),
]


@pytest.mark.parametrize(("birth", "unified_day", "split_day", "hour_basis"), ZI_CASES)
def test_zi_hour_rules_late_night(engine, birth, unified_day, split_day, hour_basis):
    unified = engine.calculate(solar(2024, 5, 10, birth, "unified"))
    split = engine.calculate(solar(2024, 5, 10, birth, "split"))
    assert unified.pillar_day_date == unified_day
    assert split.pillar_day_date == split_day
    assert unified.pillars.day.name == PillarCalculator.day_pillar(unified_day).name
    assert split.pillars.day.name == PillarCalculator.day_pillar(split_day).name
    expected_branch = PillarCalculator.hour_branch(birth.hour)
    expected_hour = PillarCalculator.hour_pillar(PillarCalculator.day_pillar(hour_basis).index % 10, expected_branch)
    assert unified.pillars.hour == split.pillars.hour == expected_hour
    assert unified.lunar_date == split.lunar_date  # 음력 표기는 입력 날짜 기준


@pytest.mark.parametrize("birth", [time(0, 0), time(0, 59)])
def test_early_zi_hour_is_same_for_both_rules(engine, birth):
    unified = engine.calculate(solar(2024, 5, 11, birth, "unified"))
    split = engine.calculate(solar(2024, 5, 11, birth, "split"))
    assert names(unified) == names(split)
    assert unified.pillar_day_date == date(2024, 5, 11)
    assert unified.pillars.hour.branch == "자"
    assert "zi_hour" in codes(unified)


def test_late_zi_equals_next_day_early_zi_under_unified(engine):
    late = engine.calculate(solar(2024, 5, 10, time(23, 30), "unified"))
    early = engine.calculate(solar(2024, 5, 11, time(0, 30), "unified"))
    assert late.pillars.day == early.pillars.day and late.pillars.hour == early.pillars.hour


def test_hour_boundary_at_one_oclock(engine):
    r1 = engine.calculate(solar(2024, 5, 11, time(0, 59)))
    r2 = engine.calculate(solar(2024, 5, 11, time(1, 0)))
    assert (r1.pillars.hour.branch, r2.pillars.hour.branch) == ("자", "축")
    assert "near_hour_boundary" in codes(r1) and "near_hour_boundary" in codes(r2)
    assert "near_hour_boundary" not in codes(engine.calculate(solar(2024, 5, 11, time(2, 0))))


def test_zi_rule_does_not_move_year_across_ipchun(engine):
    # 2025-02-03 23:30: 입춘(2025-02-03 23:10 무렵) 이후라 연주는 을사, 통자시라 일주는 2월 4일
    result = engine.calculate(solar(2025, 2, 3, time(23, 30), "unified"))
    assert result.pillars.year.name == "을사"
    assert result.pillar_day_date == date(2025, 2, 4)
    before = engine.calculate(solar(2025, 2, 3, time(22, 0), "unified"))
    assert before.pillars.year.name == "갑진"


# ---------- 서머타임·역사적 표준시 ----------

def test_dst_is_removed_for_hour_pillar(engine):
    result = engine.calculate(solar(1987, 7, 1, time(11, 30)))
    assert result.moment.utc_offset_minutes == 600 and result.moment.dst_minutes == 60
    assert result.moment.standard_datetime == datetime(1987, 7, 1, 10, 30)
    assert result.pillars.hour.branch == "사"  # 서머타임을 빼지 않으면 오시
    assert "daylight_saving_applied" in codes(result)


def test_dst_pushes_standard_time_to_previous_day(engine):
    unified = engine.calculate(solar(1987, 7, 1, time(0, 30), "unified"))
    split = engine.calculate(solar(1987, 7, 1, time(0, 30), "split"))
    assert unified.moment.standard_datetime == datetime(1987, 6, 30, 23, 30)
    assert unified.pillar_day_date == date(1987, 7, 1)
    assert split.pillar_day_date == date(1987, 6, 30)
    assert "standard_time_date_changed" in codes(unified)


def test_nonexistent_time_at_dst_start(engine):
    with pytest.raises(ManseryeokInputError) as error:
        engine.calculate(solar(1987, 5, 10, time(2, 30)))
    assert error.value.code == "nonexistent_local_time"


def test_ambiguous_time_at_dst_end_uses_dst(engine):
    result = engine.calculate(solar(1987, 10, 11, time(2, 30)))
    assert "ambiguous_local_time" in codes(result)
    assert result.moment.utc_offset_minutes == 600


@pytest.mark.parametrize(
    ("y", "m", "d", "offset"),
    [(1910, 6, 1, 510), (1930, 6, 1, 540), (1955, 1, 15, 510), (1958, 7, 1, 570), (1961, 8, 9, 510), (1961, 8, 11, 540)],
)
def test_historical_standard_offsets(engine, y, m, d, offset):
    result = engine.calculate(solar(y, m, d, time(12, 0)))
    assert result.moment.utc_offset_minutes == offset


def test_local_mean_time_before_1908(engine):
    result = engine.calculate(solar(1905, 6, 1, time(12, 0)))
    assert "local_mean_time_era" in codes(result)
    assert result.moment.utc_offset_minutes == 508  # +8:27:52 → 반올림 508분


# ---------- 시간 미상 ----------

def test_unknown_time(engine):
    result = engine.calculate(solar(2024, 5, 10))
    assert result.pillars.hour is None and result.hour_known is False
    assert result.pillar_day_date == date(2024, 5, 10)
    assert "birth_time_unknown" in codes(result)


def test_unknown_time_on_ipchun_day_warns(engine):
    result = engine.calculate(solar(2024, 2, 4))
    assert "solar_term_on_birth_date" in codes(result)
    assert result.pillars.year.name == "계묘"  # 정오는 입춘(17:27) 전


# ---------- 음력 입력 ----------

def test_lunar_input_matches_solar(engine):
    lunar = engine.calculate(ManseryeokInput("lunar", 2024, 1, 1, birth_time=time(10, 0)))
    assert lunar.solar_date == date(2024, 2, 10)
    assert names(lunar) == names(engine.calculate(solar(2024, 2, 10, time(10, 0))))


def test_leap_month_input(engine):
    normal = engine.calculate(ManseryeokInput("lunar", 2023, 2, 15))
    leap = engine.calculate(ManseryeokInput("lunar", 2023, 2, 15, is_leap_month=True))
    assert leap.lunar_date.is_leap_month and not normal.lunar_date.is_leap_month
    assert 28 <= (leap.solar_date - normal.solar_date).days <= 31


# ---------- 입력 오류 ----------

@pytest.mark.parametrize(
    ("data", "code"),
    [
        (ManseryeokInput("lunar", 2024, 2, 1, is_leap_month=True), "leap_month_not_found"),
        (ManseryeokInput("solar", 2023, 2, 29), "invalid_solar_date"),
        (ManseryeokInput("solar", 2024, 5, 1, is_leap_month=True), "leap_month_requires_lunar"),
        (ManseryeokInput("solar", 1899, 12, 31), "out_of_range"),
        (ManseryeokInput("solar", 2051, 1, 1), "out_of_range"),
        (ManseryeokInput("solar", 2024, 5, 1, zi_hour_rule="midnight"), "invalid_zi_hour_rule"),
    ],
)
def test_input_errors(engine, data, code):
    with pytest.raises(ManseryeokInputError) as error:
        engine.calculate(data)
    assert error.value.code == code


def test_future_date_with_today(engine):
    with pytest.raises(ManseryeokInputError) as error:
        engine.calculate(solar(2027, 1, 3), today=date(2027, 1, 2))
    assert error.value.code == "future_date"
    assert engine.calculate(solar(2027, 1, 2), today=date(2027, 1, 2))
