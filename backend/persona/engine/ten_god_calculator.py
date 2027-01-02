"""십성(十星) 계산: 일간과 다른 천간의 오행 생극·음양 관계. 지지는 정기(본기) 천간으로 판단합니다.

일간 기준 다른 천간의 오행이
- 같으면: 비견(같은 음양)/겁재(다른 음양) → peer
- 일간이 생하면: 식신/상관 → output
- 일간이 극하면: 편재/정재 → wealth
- 일간을 극하면: 편관/정관 → officer
- 일간을 생하면: 편인/정인 → resource
"""

from .element_table import ElementTable
from .saju_analysis_types import TenGod

# (오행 차이, 같은 음양 여부) → (코드, 이름, 그룹)
_TEN_GODS = {
    (0, True): ("bigyeon", "비견", "peer"),
    (0, False): ("geopjae", "겁재", "peer"),
    (1, True): ("siksin", "식신", "output"),
    (1, False): ("sanggwan", "상관", "output"),
    (2, True): ("pyeonjae", "편재", "wealth"),
    (2, False): ("jeongjae", "정재", "wealth"),
    (3, True): ("pyeongwan", "편관", "officer"),
    (3, False): ("jeonggwan", "정관", "officer"),
    (4, True): ("pyeonin", "편인", "resource"),
    (4, False): ("jeongin", "정인", "resource"),
}
GROUPS = ("peer", "output", "wealth", "officer", "resource")
GROUP_NAMES = {"peer": "비겁", "output": "식상", "wealth": "재성", "officer": "관성", "resource": "인성"}


class TenGodCalculator:

    def __init__(self):
        pass

    @staticmethod
    def for_stem(day_stem: int, other_stem: int) -> TenGod:
        diff = (ElementTable.stem_element(other_stem) - ElementTable.stem_element(day_stem)) % 5
        same_polarity = day_stem % 2 == other_stem % 2
        code, name, group = _TEN_GODS[(diff, same_polarity)]
        return TenGod(code=code, name=name, group=group)

    @staticmethod
    def for_branch(day_stem: int, branch: int) -> TenGod:
        return TenGodCalculator.for_stem(day_stem, ElementTable.branch_main_stem(branch))

    @staticmethod
    def group_of_element(day_stem: int, element: int) -> str:
        """일간 기준 어떤 오행이 속한 십성 그룹(음양 무관)."""
        return GROUPS[(element - ElementTable.stem_element(day_stem)) % 5]

    @staticmethod
    def element_of_group(day_stem: int, group: str) -> int:
        return (ElementTable.stem_element(day_stem) + GROUPS.index(group)) % 5
