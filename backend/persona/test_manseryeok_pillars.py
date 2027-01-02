"""4주 기본 규칙 테스트: 일주(KASI 일진 대조), 연주, 월간(五虎遁), 시간(五鼠遁), 시지 구간."""

import csv
import json
from datetime import date
from pathlib import Path

import pytest

from persona.engine.ganji_table import BRANCHES, STEMS, GanjiTable
from persona.engine.pillar_calculator import PillarCalculator
from persona.engine.solar_term_calculator import SolarTermCalculator

HERE = Path(__file__).resolve().parent
GANJI_FIXTURE = HERE / "fixtures" / "kasi_day_ganji_monthly.json"
RAW_CSV = HERE / "data" / "kasi_lunar_daily_1900_2050.csv"


def test_day_pillar_anchor():
    assert PillarCalculator.day_pillar(date(1900, 1, 1)).name == "갑술"


def test_day_pillar_matches_kasi_first_of_every_month():
    fixture = json.loads(GANJI_FIXTURE.read_text(encoding="utf-8"))["day_ganji"]
    assert len(fixture) == 151 * 12
    mismatches = {d: g for d, g in fixture.items() if PillarCalculator.day_pillar(date.fromisoformat(d)).name != g}
    assert not mismatches


@pytest.mark.skipif(not RAW_CSV.exists(), reason="KASI 원본 CSV 없음(scripts/saju_lunar_table_builder.py 로 생성)")
def test_day_pillar_matches_kasi_every_day():
    with open(RAW_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            assert PillarCalculator.day_pillar(date.fromisoformat(row["sol_date"])).name == row["lun_iljin"][:2], row["sol_date"]


@pytest.mark.parametrize(("year", "name"), [(1900, "경자"), (1984, "갑자"), (2024, "갑진"), (2026, "병오"), (2027, "정미")])
def test_year_pillar(year, name):
    assert PillarCalculator.year_pillar(year).name == name


@pytest.mark.parametrize(
    ("year", "first_month"),
    [(2024, "병인"), (2025, "무인"), (2026, "경인"), (2027, "임인"), (2028, "갑인"), (2029, "병인")],
)
def test_month_stem_five_tigers(year, first_month):
    ipchun = SolarTermCalculator().terms_for_year(year)[2]
    assert PillarCalculator.month_pillar(year, ipchun).name == first_month


def test_month_pillars_of_a_year_follow_in_order():
    terms = SolarTermCalculator()
    jeols_2024 = [t for t in terms.terms_for_year(2024) if t.is_jeol][1:]  # 입춘~대설 (사주 2024년)
    sohan_2025 = terms.terms_for_year(2025)[0]  # 소한은 사주 2024년의 마지막 달
    names = [PillarCalculator.month_pillar(2024, t).name for t in jeols_2024 + [sohan_2025]]
    assert names == ["병인", "정묘", "무진", "기사", "경오", "신미", "임신", "계유", "갑술", "을해", "병자", "정축"]


@pytest.mark.parametrize(
    ("day_stem", "zi_hour"),
    [("갑", "갑자"), ("을", "병자"), ("병", "무자"), ("정", "경자"), ("무", "임자"),
     ("기", "갑자"), ("경", "병자"), ("신", "무자"), ("임", "경자"), ("계", "임자")],
)
def test_hour_stem_five_rats(day_stem, zi_hour):
    stem_index = STEMS.index(day_stem)
    assert PillarCalculator.hour_pillar(stem_index, 0).name == zi_hour
    hai_hour = PillarCalculator.hour_pillar(stem_index, 11)  # 해시까지 12시진이 60갑자 순서로 이어집니다.
    assert hai_hour.index == (GanjiTable.sexagenary_index(STEMS.index(zi_hour[0]), 0) + 11) % 60


@pytest.mark.parametrize(
    ("hour", "branch"),
    [(23, "자"), (0, "자"), (1, "축"), (2, "축"), (3, "인"), (4, "인"), (5, "묘"), (7, "진"),
     (9, "사"), (11, "오"), (12, "오"), (13, "미"), (15, "신"), (17, "유"), (19, "술"), (21, "해"), (22, "해")],
)
def test_hour_branch_boundaries(hour, branch):
    assert BRANCHES[PillarCalculator.hour_branch(hour)] == branch


def test_sexagenary_rejects_mismatched_yin_yang():
    with pytest.raises(ValueError):
        GanjiTable.sexagenary_index(0, 1)  # 갑축은 없음
