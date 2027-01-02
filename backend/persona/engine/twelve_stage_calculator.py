"""십이운성(포태법). 양간은 장생지에서 지지 순방향, 음간은 역방향으로 12단계를 셉니다.

장생지: 갑=해, 병·무=인, 경=사, 임=신 (양간) / 을=오, 정·기=유, 신=자, 계=묘 (음간)
- 무·기 토는 화와 같은 자리를 쓰는 '화토동법(火土同法)'을 따릅니다(docs/saju-analysis-rules.md 3장).
"""

STAGES = ("장생", "목욕", "관대", "건록", "제왕", "쇠", "병", "사", "묘", "절", "태", "양")
# 천간 인덱스(갑=0 … 계=9) → 장생 지지 인덱스(자=0 … 해=11)
_BIRTH_BRANCH = (11, 6, 2, 9, 2, 9, 5, 0, 8, 3)


class TwelveStageCalculator:

    def __init__(self):
        pass

    @staticmethod
    def stage(stem: int, branch: int) -> str:
        start = _BIRTH_BRANCH[stem]
        steps = (branch - start) % 12 if stem % 2 == 0 else (start - branch) % 12
        return STAGES[steps]
