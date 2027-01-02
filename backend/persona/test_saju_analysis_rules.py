"""기본 규칙표 테스트: 지장간, 오행 관계, 십성, 십이운성, 오행 퍼센트, 신강·신약."""

import pytest

from persona.engine.element_table import ELEMENTS, HIDDEN_STEMS, ElementTable
from persona.engine.five_element_analyzer import FiveElementAnalyzer
from persona.engine.ganji_table import BRANCHES, STEMS, GanjiTable
from persona.engine.manseryeok_types import FourPillars
from persona.engine.strength_analyzer import StrengthAnalyzer
from persona.engine.ten_god_calculator import TenGodCalculator
from persona.engine.twelve_stage_calculator import TwelveStageCalculator


def pillar(name):
    return GanjiTable.pillar(GanjiTable.sexagenary_index(STEMS.index(name[0]), BRANCHES.index(name[1])))


def four(year, month, day, hour=None):
    return FourPillars(pillar(year), pillar(month), pillar(day), pillar(hour) if hour else None)


# ---------- 지장간·오행 관계 ----------

def test_hidden_stems_sum_to_30_days_and_main_qi_matches_branch_element():
    for branch, entries in HIDDEN_STEMS.items():
        assert sum(days for _, days in entries) == 30
        assert abs(sum(w for _, w in ElementTable.hidden_stem_weights(branch)) - 1) < 1e-9
        assert ELEMENTS[ElementTable.branch_element(branch)] == GanjiTable.pillar(branch).branch_element  # 인덱스 b 의 지지는 b


@pytest.mark.parametrize(
    ("subject", "other", "relation"),
    [("wood", "wood", "same"), ("wood", "fire", "generates"), ("wood", "earth", "controls"),
     ("wood", "metal", "controlled_by"), ("wood", "water", "generated_by"), ("water", "fire", "controls")],
)
def test_element_relation(subject, other, relation):
    assert ElementTable.relation(ELEMENTS.index(subject), ELEMENTS.index(other)) == relation


# ---------- 십성 ----------

@pytest.mark.parametrize(
    ("other", "name"),
    [("갑", "비견"), ("을", "겁재"), ("병", "식신"), ("정", "상관"), ("무", "편재"),
     ("기", "정재"), ("경", "편관"), ("신", "정관"), ("임", "편인"), ("계", "정인")],
)
def test_ten_gods_for_gap_day_master(other, name):
    assert TenGodCalculator.for_stem(0, STEMS.index(other)).name == name


def test_ten_gods_for_yin_day_master():
    eul = STEMS.index("을")
    assert TenGodCalculator.for_stem(eul, STEMS.index("갑")).name == "겁재"
    assert TenGodCalculator.for_stem(eul, STEMS.index("정")).name == "식신"
    assert TenGodCalculator.for_stem(eul, STEMS.index("경")).name == "정관"


@pytest.mark.parametrize(("branch", "name"), [("자", "정인"), ("오", "상관"), ("사", "식신"), ("해", "편인"), ("인", "비견")])
def test_branch_ten_god_uses_main_qi(branch, name):
    assert TenGodCalculator.for_branch(0, BRANCHES.index(branch)).name == name  # 갑 일간


# ---------- 십이운성 ----------

@pytest.mark.parametrize(
    ("stem", "birth", "rok", "emperor"),
    [("갑", "해", "인", "묘"), ("을", "오", "묘", "인"), ("병", "인", "사", "오"), ("정", "유", "오", "사"),
     ("무", "인", "사", "오"), ("기", "유", "오", "사"), ("경", "사", "신", "유"), ("신", "자", "유", "신"),
     ("임", "신", "해", "자"), ("계", "묘", "자", "해")],
)
def test_twelve_stage_key_positions(stem, birth, rok, emperor):
    s = STEMS.index(stem)
    assert TwelveStageCalculator.stage(s, BRANCHES.index(birth)) == "장생"
    assert TwelveStageCalculator.stage(s, BRANCHES.index(rok)) == "건록"
    assert TwelveStageCalculator.stage(s, BRANCHES.index(emperor)) == "제왕"


def test_twelve_stage_cycle_is_complete():
    for stem in range(10):
        assert sorted(TwelveStageCalculator.stage(stem, b) for b in range(12)) == sorted(
            ["장생", "목욕", "관대", "건록", "제왕", "쇠", "병", "사", "묘", "절", "태", "양"]
        )


# ---------- 오행 분포 ----------

def test_percentages_always_sum_to_100():
    for values in ([1, 1, 1], [2, 2, 2, 1, 1], [3, 0, 0, 0, 0], [0.333, 0.333, 0.334, 1, 7]):
        result = FiveElementAnalyzer.percentages([float(v) for v in values])
        assert round(sum(result), 1) == 100.0


def test_surface_and_weighted_distribution():
    balance = FiveElementAnalyzer().analyze(four("경오", "신사", "경진", "계미"))
    assert balance.character_count == 8
    assert balance.surface.weights == {"wood": 0, "fire": 2, "earth": 2, "metal": 3, "water": 1}
    assert balance.surface.percentages == {"wood": 0.0, "fire": 25.0, "earth": 25.0, "metal": 37.5, "water": 12.5}
    assert balance.weighted.total_weight == 9.0
    assert round(sum(balance.weighted.percentages.values()), 1) == 100.0
    assert balance.missing == ["wood"] and balance.strongest == ["metal"]
    assert "metal" in balance.excessive and "wood" in balance.deficient


def test_unknown_hour_uses_six_characters():
    balance = FiveElementAnalyzer().analyze(four("경오", "신사", "경진"))
    assert balance.character_count == 6
    assert balance.weighted.total_weight == 7.0


# ---------- 신강·신약 ----------

def test_strength_example():
    result = StrengthAnalyzer().assess(four("경오", "신사", "경진", "계미"))
    assert (result.deuk_ryeong, result.deuk_ji, result.deuk_se) == (False, True, True)
    assert 0 <= result.score <= 100 and result.level == StrengthAnalyzer.level(result.score)
    assert abs(sum(result.group_weights.values()) - 8.0) < 1e-6  # 일간 1점 제외


@pytest.mark.parametrize(
    ("score", "level"),
    [(70, "very_strong"), (69.9, "strong"), (55, "strong"), (54.9, "balanced"), (45, "balanced"),
     (44.9, "weak"), (30, "weak"), (29.9, "very_weak")],
)
def test_strength_level_thresholds(score, level):
    assert StrengthAnalyzer.level(score) == level


def test_strength_extremes():
    very_strong = StrengthAnalyzer().assess(four("임인", "갑인", "갑인", "갑자"))
    very_weak = StrengthAnalyzer().assess(four("경신", "경신", "갑신", "경오"))
    assert very_strong.level == "very_strong"
    assert very_weak.level == "very_weak"
