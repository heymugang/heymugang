"""용신·희신 규칙 테스트: 억부·조후를 분리해 판단하고, 기준이 없으면 보류하는지 확인합니다."""

import pytest

from persona.engine.element_table import ELEMENTS
from persona.engine.ganji_table import GanjiTable
from persona.engine.manseryeok_types import FourPillars
from persona.engine.saju_analysis_types import ElementBalance, ElementDistribution, StrengthAssessment
from persona.engine.useful_god_selector import UsefulGodSelector

GAP = 0  # 갑목 일간: 비겁 목, 식상 화, 재성 토, 관성 금, 인성 수


def strength(score, level, **groups):
    weights = {"peer": 0.0, "output": 0.0, "wealth": 0.0, "officer": 0.0, "resource": 0.0} | groups
    return StrengthAssessment(score, level, False, False, False, weights, True)


def balance(**percent):
    values = dict.fromkeys(ELEMENTS, 0.0) | percent
    dist = ElementDistribution("weighted", 9.0, values, values)
    return ElementBalance(dist, dist, [], [], [], [], [], 8)


@pytest.mark.parametrize(
    ("level", "groups", "primary", "favorable", "unfavorable", "rationale"),
    [
        ("strong", {"peer": 4, "resource": 2}, "metal", "earth", "fire", "strong_peer_heavy"),
        ("very_strong", {"peer": 2, "resource": 4}, "earth", "fire", "wood", "strong_resource_heavy"),
        ("weak", {"officer": 4, "output": 1, "wealth": 1}, "water", "metal", "earth", "weak_officer_heavy"),
        ("weak", {"output": 4, "officer": 1, "wealth": 1}, "water", "metal", "earth", "weak_output_heavy"),
        ("very_weak", {"wealth": 4, "officer": 1, "output": 1}, "wood", "water", "metal", "weak_wealth_heavy"),
    ],
)
def test_eokbu_rules(level, groups, primary, favorable, unfavorable, rationale):
    result = UsefulGodSelector.eokbu(GAP, strength(60, level, **groups))
    assert result.status == "determined"
    assert (result.primary_element, result.favorable_element, result.unfavorable_element) == (primary, favorable, unfavorable)
    assert rationale in result.rationale_codes


def test_eokbu_balanced_is_not_decided():
    result = UsefulGodSelector.eokbu(GAP, strength(50, "balanced", peer=3, officer=3))
    assert result.status == "undetermined"
    assert result.primary_element is None and result.favorable_element is None


@pytest.mark.parametrize(
    ("month_branch", "percent", "status", "primary"),
    [(0, {"fire": 5.0}, "required", "fire"), (11, {"fire": 25.0}, "satisfied", "fire"),
     (6, {"water": 10.0}, "required", "water"), (7, {"water": 20.0}, "satisfied", "water"),
     (2, {}, "not_required", None), (9, {}, "not_required", None)],
)
def test_johu_rules(month_branch, percent, status, primary):
    result = UsefulGodSelector.johu(month_branch, balance(**percent))
    assert (result.status, result.primary_element) == (status, primary)


def _pillars(month_branch):
    return FourPillars(GanjiTable.pillar(0), GanjiTable.pillar(month_branch), GanjiTable.pillar(0), None)


def test_methods_are_kept_separate_and_agreement():
    selector = UsefulGodSelector()
    # 겨울(자월), 신약 관성 과다 → 억부 수, 조후 화 → differ. 행운 기준은 억부.
    result = selector.analyze(_pillars(0), strength(35, "weak", officer=4), balance(fire=5.0))
    assert result.eokbu.primary_element == "water" and result.johu.primary_element == "fire"
    assert result.agreement == "differ"
    assert result.lucky_basis == "eokbu" and result.lucky_elements == ["water", "metal"]
    assert result.caution_elements == ["earth"]


def test_lucky_basis_falls_back_to_johu_then_balance():
    selector = UsefulGodSelector()
    johu = selector.analyze(_pillars(6), strength(50, "balanced"), balance(water=5.0, fire=40.0, wood=20.0, earth=20.0, metal=15.0))
    assert johu.eokbu.status == "undetermined" and johu.lucky_basis == "johu"
    assert johu.lucky_elements == ["water", "metal"]
    mild = selector.analyze(_pillars(2), strength(50, "balanced"), balance(wood=40.0, fire=20.0, earth=20.0, metal=15.0, water=5.0))
    assert mild.lucky_basis == "balance_supplement"
    assert mild.lucky_elements == ["water"] and mild.caution_elements == ["wood"]
    assert mild.agreement == "not_comparable"
