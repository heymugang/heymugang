"""합·충·형·파·해, 신살·귀인 판정 테스트."""

import pytest

from persona.engine.ganji_table import BRANCHES, STEMS, GanjiTable
from persona.engine.interaction_detector import InteractionDetector
from persona.engine.sinsal_detector import SinsalDetector


def pos(key, name):
    return (key, STEMS.index(name[0]), BRANCHES.index(name[1]))


def chart(*names):
    keys = ("year", "month", "day", "hour")
    return [pos(k, n) for k, n in zip(keys, names)]


def categories(found):
    return sorted((f.category, f.name) for f in found)


# ---------- 합충형파해 ----------

@pytest.mark.parametrize(
    ("a", "b", "category", "element"),
    [("갑자", "기축", "stem_combination", "earth"), ("을묘", "경술", "stem_combination", "metal"),
     ("병인", "신해", "stem_combination", "water"), ("정묘", "임진", "stem_combination", "wood"),
     ("무진", "계사", "stem_combination", "fire"), ("갑자", "경오", "stem_clash", None)],
)
def test_stem_relations(a, b, category, element):
    found = [f for f in InteractionDetector().detect([pos("year", a), pos("day", b)]) if f.category.startswith("stem")]
    assert [(f.category, f.result_element) for f in found] == [(category, element)]


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [("갑자", "을축", {"six_combination"}), ("갑자", "경오", {"clash"}), ("갑자", "정묘", {"punishment"}),
     ("갑자", "정유", {"destruction"}), ("갑자", "정미", {"harm"}), ("병인", "정사", {"punishment", "harm"}),
     ("병인", "을해", {"six_combination", "destruction"}), ("무진", "무진", {"self_punishment"}),
     ("갑자", "무진", {"half_harmony"}), ("병신", "무진", set()), ("정축", "정미", {"clash", "punishment"})],
)
def test_branch_pair_relations(a, b, expected):
    found = {f.category for f in InteractionDetector().detect([pos("year", a), pos("day", b)]) if not f.category.startswith("stem")}
    assert found == expected


def test_three_harmony_hides_its_half_harmonies():
    found = InteractionDetector().detect(chart("병신", "갑자", "무진"))
    names = [f.name for f in found]
    assert "신자진 삼합" in names
    assert not [f for f in found if f.category == "half_harmony"]


def test_directional_and_three_punishment():
    found = InteractionDetector().detect(chart("경오", "신사", "경진", "계미"))
    assert ("directional_harmony", "사오미 방합") in categories(found)
    found = InteractionDetector().detect(chart("병인", "정사", "경신", "무자"))
    assert ("punishment", "인사신 삼형") in categories(found)


def test_unknown_hour_means_no_hour_relations():
    found = InteractionDetector().detect(chart("경오", "신사", "경진"))
    assert all("hour" not in f.positions for f in found)


def test_external_luck_relations():
    natal = chart("경오", "신사", "경진", "계미")
    found = InteractionDetector().detect_with_external("annual_luck", (0, 0), natal)  # 갑자년
    assert ("clash", "자오충") in categories(found)
    assert ("stem_clash", "갑경충") in categories(found)


# ---------- 신살·귀인 ----------

def test_nobles_and_sinsal_example():
    nobles, sinsal = SinsalDetector().detect(chart("경오", "신사", "경진", "계미"))
    assert {(n.code, tuple(n.positions)) for n in nobles} == {
        ("cheoneul", ("hour",)), ("cheondeok", ("month",)), ("woldeok", ("year", "day")),
    }
    assert {(s.code, tuple(s.positions)) for s in sinsal} == {("goegang", ("day",))}


@pytest.mark.parametrize(("day_stem", "branches"), [("갑", "축미"), ("을", "자신"), ("병", "해유"), ("임", "사묘"), ("신", "인오")])
def test_heavenly_noble_table(day_stem, branches):
    for branch in branches:
        stem_for_branch = next(s for s in STEMS if (STEMS.index(s) - BRANCHES.index(branch)) % 2 == 0)
        day_branch = "자" if STEMS.index(day_stem) % 2 == 0 else "축"
        positions = [("year", STEMS.index(stem_for_branch), BRANCHES.index(branch)), ("month", 2, 2),
                     ("day", STEMS.index(day_stem), BRANCHES.index(day_branch))]
        nobles, _ = SinsalDetector().detect(positions)
        assert any(n.code == "cheoneul" and "year" in n.positions for n in nobles), (day_stem, branch)


def test_peach_horse_canopy_from_year_and_day_branch():
    # 연지 오(인오술) → 도화 묘, 역마 신, 화개 술 / 일지 자(신자진) → 도화 유, 역마 인, 화개 진
    _, sinsal = SinsalDetector().detect(chart("갑오", "정묘", "병자", "갑술"))
    found = {(s.code, s.basis, tuple(s.positions)) for s in sinsal}
    assert ("dohwa", "year_branch", ("month",)) in found
    assert ("hwagae", "year_branch", ("hour",)) in found


def test_gongmang_and_yangin():
    assert SinsalDetector.void_branches(GanjiTable.sexagenary_index(0, 0)) == ("술", "해")  # 갑자순
    assert SinsalDetector.void_branches(GanjiTable.sexagenary_index(0, 10)) == ("신", "유")  # 갑술순
    _, sinsal = SinsalDetector().detect(chart("계해", "을묘", "갑자", "갑술"))
    found = {(s.code, tuple(s.positions)) for s in sinsal}
    assert ("gongmang", ("year", "hour")) in found  # 갑자순 공망 술·해
    assert ("yangin", ("month",)) in found  # 갑 일간 양인 묘


def test_yin_day_master_has_no_yangin():
    _, sinsal = SinsalDetector().detect(chart("갑인", "병인", "을묘", "기묘"))
    assert not [s for s in sinsal if s.code == "yangin"]
