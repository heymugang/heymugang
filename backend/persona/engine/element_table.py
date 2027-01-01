"""오행·지장간 기본표. 근거와 선택한 유파는 docs/saju-analysis-rules.md 1장을 따릅니다.

오행 인덱스: 0=목(wood) 1=화(fire) 2=토(earth) 3=금(metal) 4=수(water)
- 상생: e → (e + 1) % 5 (목생화 …), 상극: e → (e + 2) % 5 (목극토 …)
"""

from typing import Literal

ELEMENTS = ("wood", "fire", "earth", "metal", "water")
ELEMENT_NAMES = {"wood": "목", "fire": "화", "earth": "토", "metal": "금", "water": "수"}
ELEMENT_HANJA = {"wood": "木", "fire": "火", "earth": "土", "metal": "金", "water": "水"}

ElementRelation = Literal["same", "generates", "generated_by", "controls", "controlled_by"]

# 지지 인덱스(자=0 … 해=11) → 지장간 (천간 인덱스, 월률분야 일수). 마지막 항목이 정기(본기)입니다.
# 근거: 월률분야 지장간표(여기·중기·정기, 한 달 30일 기준)
HIDDEN_STEMS: dict[int, tuple[tuple[int, int], ...]] = {
    0: ((8, 10), (9, 20)),  # 자: 임10 계20
    1: ((9, 9), (7, 3), (5, 18)),  # 축: 계9 신3 기18
    2: ((4, 7), (2, 7), (0, 16)),  # 인: 무7 병7 갑16
    3: ((0, 10), (1, 20)),  # 묘: 갑10 을20
    4: ((1, 9), (9, 3), (4, 18)),  # 진: 을9 계3 무18
    5: ((4, 7), (6, 7), (2, 16)),  # 사: 무7 경7 병16
    6: ((2, 10), (5, 9), (3, 11)),  # 오: 병10 기9 정11
    7: ((3, 9), (1, 3), (5, 18)),  # 미: 정9 을3 기18
    8: ((4, 7), (8, 7), (6, 16)),  # 신: 무7 임7 경16
    9: ((6, 10), (7, 20)),  # 유: 경10 신20
    10: ((7, 9), (3, 3), (4, 18)),  # 술: 신9 정3 무18
    11: ((4, 7), (0, 7), (8, 16)),  # 해: 무7 갑7 임16
}


class ElementTable:

    def __init__(self):
        pass

    @staticmethod
    def stem_element(stem_index: int) -> int:
        return stem_index // 2

    @staticmethod
    def branch_main_stem(branch_index: int) -> int:
        """지지의 정기(본기) 천간 인덱스."""
        return HIDDEN_STEMS[branch_index][-1][0]

    @staticmethod
    def branch_element(branch_index: int) -> int:
        return ElementTable.stem_element(ElementTable.branch_main_stem(branch_index))

    @staticmethod
    def hidden_stem_weights(branch_index: int) -> tuple[tuple[int, float], ...]:
        """지장간별 비중(월률분야 일수 / 30). 합계 1.0."""
        entries = HIDDEN_STEMS[branch_index]
        total = sum(days for _, days in entries)
        return tuple((stem, days / total) for stem, days in entries)

    @staticmethod
    def generated_by(element: int) -> int:
        """element 를 생해 주는 오행(인성 방향)."""
        return (element - 1) % 5

    @staticmethod
    def controlled_by(element: int) -> int:
        """element 를 극하는 오행."""
        return (element - 2) % 5

    @staticmethod
    def relation(subject: int, other: int) -> ElementRelation:
        """subject 입장에서 other 와의 관계."""
        diff = (other - subject) % 5
        return ("same", "generates", "controls", "controlled_by", "generated_by")[diff]
