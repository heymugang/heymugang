"""신살·귀인 판정(docs/saju-analysis-rules.md 6장). 흉한 일을 단정하는 해석은 엔진에 두지 않고 코드·기준만 반환합니다.

귀인: 천을귀인(일간), 문창귀인(일간), 천덕귀인(월지), 월덕귀인(월지)
신살: 도화·역마·화개(년지·일지 삼합 기준), 양인(양 일간), 괴강(일주), 백호(각 기둥), 공망(일주 순중공망)
"""

from typing import Literal

from .ganji_table import BRANCHES
from .saju_analysis_types import PillarKey, SinsalItem, Tone

# 천간 인덱스 → 지지 인덱스들
HEAVENLY_NOBLE = {0: (1, 7), 4: (1, 7), 6: (1, 7), 1: (0, 8), 5: (0, 8), 2: (11, 9), 3: (11, 9), 8: (5, 3), 9: (5, 3), 7: (2, 6)}
LITERARY_NOBLE = {0: 5, 1: 6, 2: 8, 3: 9, 4: 8, 5: 9, 6: 11, 7: 0, 8: 2, 9: 3}
# 월지 → 천덕귀인 글자 ("stem", 인덱스) 또는 ("branch", 인덱스)
HEAVENLY_VIRTUE = {2: ("stem", 3), 3: ("branch", 8), 4: ("stem", 8), 5: ("stem", 7), 6: ("branch", 11), 7: ("stem", 0),
                   8: ("stem", 9), 9: ("branch", 2), 10: ("stem", 2), 11: ("stem", 1), 0: ("branch", 5), 1: ("stem", 6)}
# 월지 삼합 그룹 → 월덕귀인 천간
MONTHLY_VIRTUE = {frozenset({2, 6, 10}): 2, frozenset({8, 0, 4}): 8, frozenset({11, 3, 7}): 0, frozenset({5, 9, 1}): 6}
# 삼합 그룹 → (도화, 역마, 화개)
TRIAD_SINSAL = {frozenset({2, 6, 10}): (3, 8, 10), frozenset({8, 0, 4}): (9, 2, 4),
                frozenset({5, 9, 1}): (6, 11, 1), frozenset({11, 3, 7}): (0, 5, 7)}
YANGIN = {0: 3, 2: 6, 4: 6, 6: 9, 8: 0}  # 양 일간 → 제왕 지지
GOEGANG = {16, 46, 58, 28, 34}  # 경진·경술·임진·임술·무술 (60갑자 인덱스)
BAEKHO = {40, 31, 22, 13, 4, 58, 49}  # 갑진·을미·병술·정축·무진·임술·계축

Position = tuple[PillarKey, int, int]


class SinsalDetector:

    def __init__(self):
        pass

    def detect(self, positions: list[Position]) -> tuple[list[SinsalItem], list[SinsalItem]]:
        """(귀인 목록, 신살 목록)."""
        by_key = {key: (stem, branch) for key, stem, branch in positions}
        day_stem, day_branch = by_key["day"]
        month_branch = by_key["month"][1]
        year_branch = by_key["year"][1]
        nobles: list[SinsalItem] = []
        sinsal: list[SinsalItem] = []

        def branch_hits(targets: tuple[int, ...] | set[int], exclude: PillarKey | None = None) -> list[PillarKey]:
            return [key for key, _, branch in positions if branch in targets and key != exclude]

        def add(bucket: list[SinsalItem], code: str, name: str, kind: Literal["noble", "sinsal"], basis: str,
                hits: list[PillarKey], tone: Tone) -> None:
            if hits:
                bucket.append(SinsalItem(code, name, kind, basis, hits, tone))

        add(nobles, "cheoneul", "천을귀인", "noble", "day_stem", branch_hits(HEAVENLY_NOBLE[day_stem]), "positive")
        add(nobles, "munchang", "문창귀인", "noble", "day_stem", branch_hits((LITERARY_NOBLE[day_stem],)), "positive")
        kind, target = HEAVENLY_VIRTUE[month_branch]
        if kind == "stem":
            hits = [key for key, stem, _ in positions if stem == target]
        else:
            hits = branch_hits((target,), exclude="month")
        add(nobles, "cheondeok", "천덕귀인", "noble", "month_branch", hits, "positive")
        monthly_stem = next(stem for group, stem in MONTHLY_VIRTUE.items() if month_branch in group)
        add(nobles, "woldeok", "월덕귀인", "noble", "month_branch", [k for k, s, _ in positions if s == monthly_stem], "positive")

        for basis_key, basis_branch in (("year", year_branch), ("day", day_branch)):
            peach, horse, canopy = next(v for group, v in TRIAD_SINSAL.items() if basis_branch in group)
            basis = f"{basis_key}_branch"
            add(sinsal, "dohwa", "도화", "sinsal", basis, branch_hits((peach,), exclude=basis_key), "neutral")
            add(sinsal, "yeokma", "역마", "sinsal", basis, branch_hits((horse,), exclude=basis_key), "neutral")
            add(sinsal, "hwagae", "화개", "sinsal", basis, branch_hits((canopy,), exclude=basis_key), "neutral")
        if day_stem in YANGIN:
            add(sinsal, "yangin", "양인", "sinsal", "day_stem", branch_hits((YANGIN[day_stem],)), "caution")
        day_index = next(i for i in range(60) if i % 10 == day_stem and i % 12 == day_branch)
        if day_index in GOEGANG:
            add(sinsal, "goegang", "괴강", "sinsal", "day_pillar", ["day"], "caution")
        baekho = [key for key, stem, branch in positions if self._index(stem, branch) in BAEKHO]
        add(sinsal, "baekho", "백호", "sinsal", "pillar", baekho, "caution")
        start_branch = (day_index - day_index % 10) % 12  # 그 순(旬)의 첫 지지
        void = {(start_branch + 10) % 12, (start_branch + 11) % 12}
        add(sinsal, "gongmang", "공망", "sinsal", "day_pillar", branch_hits(void, exclude="day"), "neutral")
        return nobles, sinsal

    @staticmethod
    def void_branches(day_index: int) -> tuple[str, str]:
        start_branch = (day_index - day_index % 10) % 12
        return BRANCHES[(start_branch + 10) % 12], BRANCHES[(start_branch + 11) % 12]

    @staticmethod
    def _index(stem: int, branch: int) -> int:
        return next(i for i in range(60) if i % 10 == stem and i % 12 == branch)

