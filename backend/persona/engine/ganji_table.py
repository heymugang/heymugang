"""천간·지지·60갑자 기본표. 만세력 엔진의 모든 계산은 이 표의 인덱스(천간 0~9, 지지 0~11, 60갑자 0~59)를 씁니다."""

from .manseryeok_types import Pillar

STEMS = ("갑", "을", "병", "정", "무", "기", "경", "신", "임", "계")
STEMS_HANJA = ("甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸")
BRANCHES = ("자", "축", "인", "묘", "진", "사", "오", "미", "신", "유", "술", "해")
BRANCHES_HANJA = ("子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥")

# 오행·음양 코드: API 키·값 규칙(영문 snake_case)에 맞춰 영어 코드로 둡니다.
STEM_ELEMENTS = ("wood", "wood", "fire", "fire", "earth", "earth", "metal", "metal", "water", "water")
BRANCH_ELEMENTS = (
    "water", "earth", "wood", "wood", "earth", "fire", "fire", "earth", "metal", "metal", "earth", "water",
)


class GanjiTable:

    def __init__(self):
        pass

    @staticmethod
    def sexagenary_index(stem_index: int, branch_index: int) -> int:
        """천간·지지 인덱스 → 60갑자 인덱스. 음양이 다른 조합(예: 갑축)은 60갑자에 없어 ValueError."""
        if (stem_index - branch_index) % 2:
            raise ValueError("천간과 지지의 음양이 맞지 않습니다.")
        return next(i for i in range(60) if i % 10 == stem_index and i % 12 == branch_index)

    @staticmethod
    def pillar(index: int) -> Pillar:
        index %= 60
        stem, branch = index % 10, index % 12
        return Pillar(
            index=index,
            stem=STEMS[stem],
            branch=BRANCHES[branch],
            stem_hanja=STEMS_HANJA[stem],
            branch_hanja=BRANCHES_HANJA[branch],
            stem_element=STEM_ELEMENTS[stem],
            branch_element=BRANCH_ELEMENTS[branch],
            stem_yin_yang="yang" if stem % 2 == 0 else "yin",
            branch_yin_yang="yang" if branch % 2 == 0 else "yin",
        )
