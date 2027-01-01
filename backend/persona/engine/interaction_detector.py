"""천간 합·충, 지지 육합·삼합·반합·방합·충·형·자형·파·해 판정(docs/saju-analysis-rules.md 5장).

- 있는 기둥끼리만 봅니다. 출생 시간 미상이면 시주를 만들지 않으므로 시주 관련 관계도 없습니다.
- 반합은 왕지(자·오·묘·유)가 포함된 두 글자만 인정합니다. 방합은 세 글자가 모두 있을 때만 인정합니다.
- 대운·세운·월운 글자와 원국의 관계는 detect_with_external 로 계산합니다(외부 글자 1개 ↔ 원국 각 기둥).
"""

from itertools import combinations

from .ganji_table import BRANCHES, STEMS
from .saju_analysis_types import Interaction

STEM_COMBINATIONS = {frozenset({0, 5}): "earth", frozenset({1, 6}): "metal", frozenset({2, 7}): "water",
                     frozenset({3, 8}): "wood", frozenset({4, 9}): "fire"}
STEM_CLASHES = {frozenset({0, 6}), frozenset({1, 7}), frozenset({2, 8}), frozenset({3, 9})}
# 오미합은 화로 봅니다(토로 보는 유파도 있음).
SIX_COMBINATIONS = {frozenset({0, 1}): "earth", frozenset({2, 11}): "wood", frozenset({3, 10}): "fire",
                    frozenset({4, 9}): "metal", frozenset({5, 8}): "water", frozenset({6, 7}): "fire"}
THREE_HARMONIES = {(8, 0, 4): "water", (11, 3, 7): "wood", (2, 6, 10): "fire", (5, 9, 1): "metal"}  # 가운데가 왕지
DIRECTIONAL = {(2, 3, 4): "wood", (5, 6, 7): "fire", (8, 9, 10): "metal", (11, 0, 1): "water"}
CLASHES = {frozenset({0, 6}), frozenset({1, 7}), frozenset({2, 8}), frozenset({3, 9}), frozenset({4, 10}), frozenset({5, 11})}
PUNISHMENT_GROUPS = ({2, 5, 8}, {1, 10, 7})  # 인사신(무은지형), 축술미(지세지형)
PUNISHMENT_PAIR = frozenset({0, 3})  # 자묘(무례지형)
SELF_PUNISHMENT = {4, 6, 9, 11}  # 진진·오오·유유·해해
DESTRUCTIONS = {frozenset({0, 9}), frozenset({6, 3}), frozenset({5, 8}), frozenset({2, 11}), frozenset({4, 1}), frozenset({10, 7})}
HARMS = {frozenset({0, 7}), frozenset({1, 6}), frozenset({2, 5}), frozenset({3, 4}), frozenset({8, 11}), frozenset({9, 10})}

Position = tuple[str, int, int]  # (위치 키, 천간 인덱스, 지지 인덱스)


class InteractionDetector:

    def __init__(self):
        pass

    def detect(self, positions: list[Position]) -> list[Interaction]:
        found: list[Interaction] = []
        for a, b in combinations(positions, 2):
            found.extend(self._stem_pair(a, b))
            found.extend(self._branch_pair(a, b))
        groups = self._branch_groups(positions)
        full_harmonies = {g.result_element for g in groups if g.category == "three_harmony"}
        # 삼합이 온전히 있으면 그 안의 반합은 따로 표시하지 않습니다.
        found = [f for f in found if not (f.category == "half_harmony" and f.result_element in full_harmonies)]
        return found + groups

    def detect_with_external(self, external_key: str, external: tuple[int, int], natal: list[Position]) -> list[Interaction]:
        """운(대운·세운·월운)의 간지 1개와 원국 각 기둥의 천간·지지 쌍 관계."""
        outside: Position = (external_key, external[0], external[1])
        found: list[Interaction] = []
        for position in natal:
            found.extend(self._stem_pair(outside, position))
            found.extend(self._branch_pair(outside, position))
        return found

    # ---------- 두 글자 ----------

    @staticmethod
    def _stem_pair(a: Position, b: Position) -> list[Interaction]:
        pair = frozenset({a[1], b[1]})
        keys = [a[0], b[0]]
        chars = [STEMS[a[1]], STEMS[b[1]]]
        if pair in STEM_COMBINATIONS:
            return [Interaction("stem_combination", f"{chars[0]}{chars[1]}합", keys, chars, STEM_COMBINATIONS[pair])]
        if pair in STEM_CLASHES:
            return [Interaction("stem_clash", f"{chars[0]}{chars[1]}충", keys, chars)]
        return []

    @staticmethod
    def _branch_pair(a: Position, b: Position) -> list[Interaction]:
        x, y = a[2], b[2]
        pair = frozenset({x, y})
        keys = [a[0], b[0]]
        chars = [BRANCHES[x], BRANCHES[y]]
        label = f"{chars[0]}{chars[1]}"
        found = []
        if pair in SIX_COMBINATIONS:
            found.append(Interaction("six_combination", f"{label}합", keys, chars, SIX_COMBINATIONS[pair]))
        for group, element in THREE_HARMONIES.items():
            if x != y and {x, y} <= set(group) and group[1] in (x, y):
                found.append(Interaction("half_harmony", f"{label} 반합", keys, chars, element))
        if pair in CLASHES:
            found.append(Interaction("clash", f"{label}충", keys, chars))
        if x != y and (any({x, y} <= g for g in PUNISHMENT_GROUPS) or pair == PUNISHMENT_PAIR):
            found.append(Interaction("punishment", f"{label}형", keys, chars))
        if x == y and x in SELF_PUNISHMENT:
            found.append(Interaction("self_punishment", f"{label} 자형", keys, chars))
        if pair in DESTRUCTIONS:
            found.append(Interaction("destruction", f"{label}파", keys, chars))
        if pair in HARMS:
            found.append(Interaction("harm", f"{label}해", keys, chars))
        return found

    # ---------- 세 글자 ----------

    @staticmethod
    def _branch_groups(positions: list[Position]) -> list[Interaction]:
        found = []
        branch_keys: dict[int, list[str]] = {}
        for key, _, branch in positions:
            branch_keys.setdefault(branch, []).append(key)
        present = set(branch_keys)
        for group, element in THREE_HARMONIES.items():
            if set(group) <= present:
                keys = [branch_keys[b][0] for b in group]
                chars = [BRANCHES[b] for b in group]
                found.append(Interaction("three_harmony", f"{''.join(chars)} 삼합", keys, chars, element))
        for group, element in DIRECTIONAL.items():
            if set(group) <= present:
                keys = [branch_keys[b][0] for b in group]
                chars = [BRANCHES[b] for b in group]
                found.append(Interaction("directional_harmony", f"{''.join(chars)} 방합", keys, chars, element))
        for group in PUNISHMENT_GROUPS:
            if group <= present:
                ordered = sorted(group)
                keys = [branch_keys[b][0] for b in ordered]
                chars = [BRANCHES[b] for b in ordered]
                found.append(Interaction("punishment", f"{''.join(chars)} 삼형", keys, chars))
        return found
