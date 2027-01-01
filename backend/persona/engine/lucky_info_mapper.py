"""오행별 행운 정보 규칙표(docs/saju-analysis-rules.md 10장). 오행 배속의 전통 대응(색·방위·하도수·계절·맛)만 씁니다."""

from .saju_analysis_types import LuckyInfo, UsefulGodAnalysis

ELEMENT_LUCK = {
    "wood": {"colors": ["초록", "청색"], "directions": ["동쪽"], "numbers": [3, 8], "seasons": ["봄"], "tastes": ["신맛"]},
    "fire": {"colors": ["빨강", "주황"], "directions": ["남쪽"], "numbers": [2, 7], "seasons": ["여름"], "tastes": ["쓴맛"]},
    "earth": {"colors": ["노랑", "갈색"], "directions": ["중앙"], "numbers": [5, 10], "seasons": ["환절기"], "tastes": ["단맛"]},
    "metal": {"colors": ["흰색", "금색"], "directions": ["서쪽"], "numbers": [4, 9], "seasons": ["가을"], "tastes": ["매운맛"]},
    "water": {"colors": ["검정", "남색"], "directions": ["북쪽"], "numbers": [1, 6], "seasons": ["겨울"], "tastes": ["짠맛"]},
}


class LuckyInfoMapper:

    def __init__(self):
        pass

    @staticmethod
    def map(useful: UsefulGodAnalysis) -> LuckyInfo:
        def collect(field: str) -> list:
            values: list = []
            for element in useful.lucky_elements:
                for value in ELEMENT_LUCK[element][field]:
                    if value not in values:
                        values.append(value)
            return values

        return LuckyInfo(
            basis=useful.lucky_basis,
            elements=list(useful.lucky_elements),
            colors=collect("colors"),
            directions=collect("directions"),
            numbers=collect("numbers"),
            seasons=collect("seasons"),
            tastes=collect("tastes"),
        )
