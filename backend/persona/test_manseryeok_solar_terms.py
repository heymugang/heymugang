"""24절기 계산 정확도 테스트. 실행: backend/ 에서 python -m pytest persona/test_manseryeok_solar_terms.py"""

from datetime import datetime, timedelta, timezone

import pytest

from persona.engine.manseryeok_types import ManseryeokInputError
from persona.engine.solar_term_calculator import SolarTermCalculator

KST = timezone(timedelta(hours=9))
TOLERANCE = timedelta(minutes=2)

# 공개 천문 자료에 분 단위로 공표된 절기 시각(KST). KASI 24절기 API 키 등록 후 전 기간 대조로 확장합니다.
PUBLISHED_TERMS = [
    (2000, "춘분", "2000-03-20 16:35"),
    (2023, "입춘", "2023-02-04 11:43"),
    (2024, "입춘", "2024-02-04 17:27"),
    (2024, "춘분", "2024-03-20 12:06"),
    (2024, "하지", "2024-06-21 05:51"),
    (2024, "추분", "2024-09-22 21:44"),
    (2024, "동지", "2024-12-21 18:21"),
    (2025, "입춘", "2025-02-03 23:10"),
    (2026, "입춘", "2026-02-04 05:02"),
]


@pytest.fixture(scope="module")
def calculator():
    return SolarTermCalculator()


def find(calculator, year, name):
    return next(t for t in calculator.terms_for_year(year) if t.name == name)


@pytest.mark.parametrize(("year", "name", "expected"), PUBLISHED_TERMS)
def test_matches_published_instants(calculator, year, name, expected):
    instant = find(calculator, year, name).instant_utc
    reference = datetime.strptime(expected, "%Y-%m-%d %H:%M").replace(tzinfo=KST)
    assert abs(instant - reference) <= TOLERANCE, instant.astimezone(KST)


def test_instant_is_where_sun_reaches_target_longitude(calculator):
    for year in (1900, 1955, 1988, 2027, 2050):
        for term in calculator.terms_for_year(year):
            jd_ut = calculator.utc_to_jd(term.instant_utc)
            jde = jd_ut + calculator.delta_t_seconds(year + 0.5) / 86400
            diff = (calculator.apparent_solar_longitude(jde) - term.longitude + 180) % 360 - 180
            assert abs(diff) < 0.001, (year, term.name, diff)  # 0.001° ≈ 1.5분


def test_every_year_has_24_ordered_terms_in_that_year(calculator):
    for year in range(1899, 2052):
        terms = calculator.terms_for_year(year)
        assert [t.index for t in terms] == list(range(24))
        assert all(t.instant_utc.astimezone(KST).year == year for t in terms)
        gaps = [(b.instant_utc - a.instant_utc).total_seconds() / 86400 for a, b in zip(terms, terms[1:])]
        assert all(14.0 < gap < 16.5 for gap in gaps), (year, gaps)


def test_jeol_flags_and_names(calculator):
    terms = calculator.terms_for_year(2027)
    assert [t.name for t in terms if t.is_jeol] == [
        "소한", "입춘", "경칩", "청명", "입하", "망종", "소서", "입추", "백로", "한로", "입동", "대설",
    ]
    assert find(calculator, 2027, "입춘").longitude == 315
    assert find(calculator, 2027, "춘분").longitude == 0


def test_delta_t_is_continuous_at_polynomial_boundaries(calculator):
    for boundary in (1900, 1920, 1941, 1961, 1986, 2005, 2050):
        jump = abs(calculator.delta_t_seconds(boundary) - calculator.delta_t_seconds(boundary - 1e-6))
        assert jump < 1.5, (boundary, jump)


def test_jeol_terms_around(calculator):
    instant = datetime(2024, 2, 10, tzinfo=timezone.utc)
    previous, following = calculator.jeol_terms_around(instant)
    assert (previous.name, previous.instant_utc.year) == ("입춘", 2024)
    assert following.name == "경칩"
    early_january = datetime(2024, 1, 2, tzinfo=timezone.utc)
    previous, following = calculator.jeol_terms_around(early_january)
    assert (previous.name, previous.instant_utc.year) == ("대설", 2023)
    assert following.name == "소한"


def test_out_of_range_year(calculator):
    with pytest.raises(ManseryeokInputError) as error:
        calculator.terms_for_year(1700)
    assert error.value.code == "out_of_range"
