"""한국 음력 ↔ 양력 변환 테스트. KASI 원본 CSV(backend/persona/data/, gitignore)가 있으면 전 기간 대조도 실행합니다."""

import csv
from datetime import date, timedelta
from pathlib import Path

import pytest

from persona.engine.lunar_calendar_converter import LunarCalendarConverter, _load_table
from persona.engine.manseryeok_types import ManseryeokInputError

RAW_CSV = Path(__file__).resolve().parent / "data" / "kasi_lunar_daily_1900_2050.csv"


@pytest.fixture(scope="module")
def converter():
    return LunarCalendarConverter()


@pytest.mark.parametrize(
    ("solar", "lunar"),
    [
        (date(1900, 1, 1), (1899, 12, 1, False)),
        (date(2024, 2, 10), (2024, 1, 1, False)),  # 2024 설날
        (date(2025, 1, 29), (2025, 1, 1, False)),  # 2025 설날
        (date(2024, 9, 17), (2024, 8, 15, False)),  # 2024 추석
    ],
)
def test_known_dates(converter, solar, lunar):
    result = converter.solar_to_lunar(solar)
    assert (result.year, result.month, result.day, result.is_leap_month) == lunar
    assert converter.lunar_to_solar(*lunar) == solar


@pytest.mark.parametrize(("year", "month"), [(2020, 4), (2023, 2), (2025, 6)])
def test_known_leap_months(converter, year, month):
    leap_first = converter.lunar_to_solar(year, month, 1, is_leap_month=True)
    normal_first = converter.lunar_to_solar(year, month, 1)
    assert leap_first > normal_first  # 윤달은 같은 이름의 평달 바로 뒤에 옵니다.
    assert converter.solar_to_lunar(leap_first).is_leap_month is True


def test_leap_month_not_found(converter):
    with pytest.raises(ManseryeokInputError) as error:
        converter.lunar_to_solar(2024, 2, 1, is_leap_month=True)
    assert error.value.code == "leap_month_not_found"


def test_day_30_in_short_month(converter):
    short = next(m for m in _load_table().months if m[4] == 29 and m[1] >= 2000)
    _, year, month, leap, _ = short
    with pytest.raises(ManseryeokInputError) as error:
        converter.lunar_to_solar(year, month, 30, leap)
    assert error.value.code == "invalid_lunar_day"
    assert converter.lunar_to_solar(year, month, 29, leap)


@pytest.mark.parametrize("solar", [date(1899, 12, 31), date(2051, 1, 1)])
def test_out_of_range(converter, solar):
    with pytest.raises(ManseryeokInputError) as error:
        converter.solar_to_lunar(solar)
    assert error.value.code == "out_of_range"


def test_table_integrity():
    table = _load_table()
    months = table.months
    assert table.first_solar == date(1900, 1, 1) and table.last_solar == date(2050, 12, 31)
    for prev, nxt in zip(months, months[1:]):
        assert prev[0] + timedelta(days=prev[4]) == nxt[0]
        assert prev[4] in (29, 30)
    per_year: dict[int, int] = {}
    for _, year, _, _, _ in months:
        per_year[year] = per_year.get(year, 0) + 1
    assert all(count in (12, 13) for year, count in per_year.items() if 1900 <= year <= 2049)
    assert all(sum(1 for m in months if m[1] == year and m[3]) <= 1 for year in per_year)


def test_round_trip_every_day(converter):
    day = date(1900, 1, 1)
    while day <= date(2050, 12, 31):
        lunar = converter.solar_to_lunar(day)
        assert converter.lunar_to_solar(lunar.year, lunar.month, lunar.day, lunar.is_leap_month) == day
        day += timedelta(days=1)


@pytest.mark.skipif(not RAW_CSV.exists(), reason="KASI 원본 CSV 없음(scripts/saju_lunar_table_builder.py 로 생성)")
def test_every_day_matches_kasi(converter):
    with open(RAW_CSV, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == (date(2050, 12, 31) - date(1900, 1, 1)).days + 1
    for row in rows:
        lunar = converter.solar_to_lunar(date.fromisoformat(row["sol_date"]))
        assert (lunar.year, lunar.month, lunar.day, int(lunar.is_leap_month), lunar.month_days) == (
            int(row["lun_year"]), int(row["lun_month"]), int(row["lun_day"]), int(row["lun_leap"]), int(row["lun_nday"]),
        ), row["sol_date"]
