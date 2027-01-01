"""규칙 기반 사주 풀이(persona/reading) 테스트. 규칙: docs/saju-reading-rules.md

확인: 모든 항목 생성, 같은 사주 같은 풀이, 사주별 개인화, 대운 범위 부족 연령대 미표시, 금지 표현·AI 표현 없음,
개인정보 미포함, 계산값(간지)과 문장 일치, 문구 표 누락 없음, /saju/chart 응답 연동.
"""

import dataclasses
import json
import re
from datetime import date, time, timedelta
from typing import get_args

import pytest

from persona.engine.manseryeok_calculator import ManseryeokCalculator
from persona.engine.manseryeok_types import ManseryeokInput
from persona.engine.saju_analysis_types import Interaction, SajuAnalysis
from persona.engine.saju_analyzer import SajuAnalyzer
from persona.reading.content.field_content import AFFINITY_FIT_TEXT, AFFINITY_RELATION_TEXT, FIELD_YEAR_ADVICE, HEALTH_HABIT, SINSAL_TEXT
from persona.reading.content.luck_content import GROUP_ADVICE, GROUP_LUCK_THEME, LIFE_STAGE, TEN_GOD_LUCK
from persona.reading.content.personality_content import (
    DAY_MASTER_PROFILES,
    DOMINANT_GROUP_TEXT,
    ELEMENT_EXCESS_TEXT,
    ELEMENT_MISSING_TEXT,
    LUCKY_BASIS_TEXT,
    STRENGTH_TEXT,
    USEFUL_ELEMENT_ACTIVITY,
    WEAKEST_GROUP_TEXT,
)
from persona.reading.reading_text_helper import ReadingTextHelper
from persona.reading.reading_types import FIELD_CODES, INTERACTION_KINDS, SajuReading
from persona.reading.saju_reading_builder import SajuReadingBuilder
from persona.test_saju_chart_api import BASE, post, store_calls  # noqa: F401  (store_calls 는 pytest fixture)
from spokes.member.test_member import supabase  # noqa: F401  (store_calls 가 쓰는 pytest fixture)

TODAY = date(2027, 1, 2)
ELEMENTS = ("wood", "fire", "earth", "metal", "water")
GROUPS = ("peer", "output", "wealth", "officer", "resource")
TEN_GOD_CODES = ("bigyeon", "geopjae", "siksin", "sanggwan", "pyeonjae", "jeongjae", "pyeongwan", "jeonggwan", "pyeonin", "jeongin")
STEMS = ("갑", "을", "병", "정", "무", "기", "경", "신", "임", "계")
SINSAL_CODES = ("cheoneul", "munchang", "cheondeok", "woldeok", "dohwa", "yeokma", "hwagae", "yangin", "goegang", "baekho", "gongmang")

# 사망·수명·질병 예측, 확정 표현, AI 표현(실제 AI 를 쓰지 않으므로) 금지
FORBIDDEN = re.compile(
    r"사망|죽음|죽을|죽는|수명|단명|요절|질병|발병|병원|병에 걸|암\s|암이|수술|사고사|불치|"
    r"반드시|틀림없|100%|확실히|무조건|절대로|AI|인공지능|GPT|챗봇"
)
BROKEN = re.compile(r"[{}]|None|을를|은는|이에요예요|\s{2,}")


def analyze(year: int, month: int, day: int, birth_time: time | None, gender: str = "female",
            calendar: str = "solar", leap: bool = False) -> SajuAnalysis:
    result = ManseryeokCalculator().calculate(
        ManseryeokInput(calendar_type=calendar, year=year, month=month, day=day, birth_time=birth_time,
                        is_leap_month=leap, zi_hour_rule="unified"),
        today=TODAY,
    )
    return SajuAnalyzer().analyze(result, gender, today=TODAY)


def texts(reading: SajuReading) -> list[str]:
    """풀이에 들어 있는 모든 문장."""
    found: list[str] = []

    def walk(value: object) -> None:
        if isinstance(value, str):
            found.append(value)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(dataclasses.asdict(reading))
    return found


@pytest.fixture(scope="module")
def base_analysis() -> SajuAnalysis:
    return analyze(1990, 5, 15, time(14, 30))


# ---------- 항목 구성 ----------

def test_reading_has_every_section(base_analysis):
    reading = SajuReadingBuilder().build(base_analysis)
    assert reading.reading_version == "1.0.0"
    assert reading.personality.headline.endswith("경금(庚金)")
    assert len(reading.personality.strengths) == 3 and 2 <= len(reading.personality.cautions) <= 4
    assert reading.lifetime.summary and len(reading.lifetime.paragraphs) >= 2
    assert [b.decade for b in reading.age_bands] == [10, 20, 30, 40, 50, 60, 70, 80, 90]
    assert all(b.available and len(b.lines) == 3 for b in reading.age_bands)
    assert [y.year for y in reading.years] == [2027, 2028]
    assert all(2 <= len(y.good_news) <= 3 and 2 <= len(y.cautions) <= 3 for y in reading.years)
    assert len(reading.months) == 24
    assert tuple(f.field for f in reading.fields) == FIELD_CODES
    assert all(f.summary and f.advice for f in reading.fields)
    assert sorted(a.element for a in reading.affinities) == sorted(ELEMENTS)
    assert len(reading.letter.paragraphs) >= 4 and reading.letter.closing


def test_months_follow_engine_monthly_luck(base_analysis):
    reading = SajuReadingBuilder().build(base_analysis)
    expected = [(y, m.order, m.luck.pillar.name) for y in sorted(base_analysis.monthly_luck) for m in base_analysis.monthly_luck[y]]
    assert [(m.saju_year, m.order) for m in reading.months] == [(y, o) for y, o, _ in expected]
    # 월운 문장은 그 달의 실제 간지로 시작합니다.
    assert all(m.text.startswith(f"{name}월") for m, (_, _, name) in zip(reading.months, expected))


def test_same_chart_gives_same_reading(base_analysis):
    first = SajuReadingBuilder().build(base_analysis)
    second = SajuReadingBuilder().build(analyze(1990, 5, 15, time(14, 30)))
    assert first == second


def test_reading_is_personalized_across_charts():
    start = date(1990, 1, 1)
    charts = [analyze(d.year, d.month, d.day, time(9, 0)) for d in (start + timedelta(days=i * 7) for i in range(40))]
    readings = [SajuReadingBuilder().build(a) for a in charts]
    assert len({r.personality.headline for r in readings}) == 10  # 일간 10가지
    assert len({r.personality.summary for r in readings}) >= 15
    assert len({json.dumps(dataclasses.asdict(r), ensure_ascii=False) for r in readings}) == len(readings)
    assert len({r.letter.paragraphs[0] for r in readings}) >= 10


def test_year_summary_uses_engine_pillar(base_analysis):
    reading = SajuReadingBuilder().build(base_analysis)
    for annual, year in zip(base_analysis.annual_luck, reading.years):
        pillar = annual.luck.pillar
        assert year.summary.startswith(f"{annual.year}년은 {pillar.name}({pillar.stem_hanja}{pillar.branch_hanja})의 해예요.")
        assert annual.luck.stem_ten_god.name in year.summary
        others = [a.luck.pillar.name for a in base_analysis.annual_luck if a.year != annual.year]
        assert not any(name in year.summary for name in others)


def test_band_reading_names_the_engine_major_luck(base_analysis):
    reading = SajuReadingBuilder().build(base_analysis)
    cycles = {c.order: c.luck.pillar.name for c in base_analysis.major_luck.cycles}
    for band, text in zip(base_analysis.age_bands, reading.age_bands):
        if band.dominant_cycle_order:
            assert f"{cycles[band.dominant_cycle_order]} 대운" in text.lines[0]
        else:
            assert "대운이 시작되기 전" in text.lines[0]


# ---------- 안전 ----------

def test_incomplete_band_has_no_reading(base_analysis):
    bands = list(base_analysis.age_bands)
    bands[-1] = dataclasses.replace(bands[-1], coverage_complete=False)
    reading = SajuReadingBuilder().build(dataclasses.replace(base_analysis, age_bands=bands))
    assert reading.age_bands[-1].available is False and reading.age_bands[-1].lines == []
    assert all(b.available for b in reading.age_bands[:-1])


def test_unknown_birth_time_reading_is_complete():
    analysis = analyze(1985, 11, 3, None, "male")
    reading = SajuReadingBuilder().build(analysis)
    assert len(reading.fields) == 8 and len(reading.age_bands) == 9
    assert all(not BROKEN.search(t) for t in texts(reading))


def test_reading_contains_no_personal_data(base_analysis):
    body = json.dumps(dataclasses.asdict(SajuReadingBuilder().build(base_analysis)), ensure_ascii=False)
    for value in ("1990", "05-15", "5월 15일", "14:30", "14시", "여성", "female"):
        assert value not in body


def test_health_reading_gives_habits_not_predictions(base_analysis):
    health = next(f for f in SajuReadingBuilder().build(base_analysis).fields if f.field == "health")
    assert "건강 상태를 판단하지 않아요" in health.summary
    assert "전문가와 상담" in health.summary


def test_no_forbidden_or_broken_text_across_many_charts():
    """1920~2021년 양력 생일을 고르게 훑어(시간 있음·미상, 성별 교대) 모든 문장을 검사합니다."""
    start, seen_sinsal = date(1920, 1, 3), set()
    for i in range(260):
        day = start + timedelta(days=i * 143)
        birth_time = None if i % 3 == 0 else time((i * 5) % 24, (i * 13) % 60)
        analysis = analyze(day.year, day.month, day.day, birth_time, "male" if i % 2 else "female")
        seen_sinsal |= {s.code for s in [*analysis.nobles, *analysis.sinsal]}
        reading = SajuReadingBuilder().build(analysis)
        for text in texts(reading):
            assert not FORBIDDEN.search(text), text
            assert not BROKEN.search(text), text
        if day.year not in {a.year for a in analysis.annual_luck}:
            # 생년은 풀이 문장에 나오지 않습니다(세운 연도와 같은 해에 태어난 경우만 제외).
            assert str(day.year) not in json.dumps(dataclasses.asdict(reading), ensure_ascii=False)
    assert seen_sinsal <= set(SINSAL_TEXT)


def test_every_content_text_is_safe():
    import persona.reading.content.field_content as field_content
    import persona.reading.content.letter_content as letter_content
    import persona.reading.content.luck_content as luck_content
    import persona.reading.content.personality_content as personality_content

    values: list[str] = []

    def walk(value: object) -> None:
        if isinstance(value, str):
            values.append(value)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple, frozenset)):
            for item in value:
                walk(item)
        elif dataclasses.is_dataclass(value):
            walk(dataclasses.asdict(value))

    for module in (field_content, letter_content, luck_content, personality_content):
        for name, value in vars(module).items():
            if name.isupper():
                walk(value)
    assert len(values) > 300
    for text in values:
        assert not FORBIDDEN.search(text), text


# ---------- 문구 표 누락 없음 ----------

def test_content_tables_cover_every_engine_code():
    assert set(DAY_MASTER_PROFILES) == set(STEMS)
    assert set(TEN_GOD_LUCK) == set(TEN_GOD_CODES)
    assert set(STRENGTH_TEXT) == {"very_strong", "strong", "balanced", "weak", "very_weak"}
    for table in (DOMINANT_GROUP_TEXT, WEAKEST_GROUP_TEXT, GROUP_LUCK_THEME, GROUP_ADVICE):
        assert set(table) == set(GROUPS)
    for table in (ELEMENT_EXCESS_TEXT, ELEMENT_MISSING_TEXT, USEFUL_ELEMENT_ACTIVITY, HEALTH_HABIT):
        assert set(table) == set(ELEMENTS)
    assert set(LUCKY_BASIS_TEXT) == {"eokbu", "johu", "balance_supplement"}
    assert set(LIFE_STAGE) == {10, 20, 30, 40, 50, 60, 70, 80, 90}
    assert set(FIELD_YEAR_ADVICE) == set(FIELD_CODES)
    assert all(set(advice) == set(GROUPS) for advice in FIELD_YEAR_ADVICE.values())
    assert set(AFFINITY_RELATION_TEXT) == {"same", "generates", "generated_by", "controls", "controlled_by"}
    assert set(AFFINITY_FIT_TEXT) == {"positive", "neutral", "caution"}
    assert set(SINSAL_TEXT) == set(SINSAL_CODES)
    categories = get_args(Interaction.__dataclass_fields__["category"].type)
    assert set(INTERACTION_KINDS) == set(categories)


@pytest.mark.parametrize(("word", "pair", "expected"), [
    ("흐름", "을/를", "흐름을"), ("협력", "을/를", "협력을"), ("시간", "이/가", "시간이"), ("자세", "이/가", "자세가"),
    ("시기", "이에요/예요", "시기예요"), ("정미", "은/는", "정미는"), ("길", "으로/로", "길로"), ("산", "으로/로", "산으로"),
])
def test_particle(word, pair, expected):
    assert ReadingTextHelper.particle(word, pair) == expected


def test_element_list_particle():
    assert ReadingTextHelper.element_list(["fire", "wood"], "을/를") == "화(火)·목(木)을"
    assert ReadingTextHelper.element_list(["water"], "을/를") == "수(水)를"


# ---------- API 연동 ----------

def test_chart_api_returns_reading(store_calls):  # noqa: F811
    result = post(BASE)
    assert result.status_code == 200, result.text
    reading = result.json()["reading"]
    assert set(reading) == {"reading_version", "personality", "lifetime", "age_bands", "years", "months", "fields", "affinities", "letter"}
    assert reading["personality"]["headline"].endswith("경금(庚金)")
    assert [f["field"] for f in reading["fields"]] == list(FIELD_CODES)
    assert len(reading["months"]) == 24 and len(reading["age_bands"]) == 9
    body = json.dumps(reading, ensure_ascii=False)
    for value in ("1990", "14:30", "female"):
        assert value not in body
