"""규칙 기반 사주 풀이 진입점: 계산 엔진 결과(SajuAnalysis) → 풀이 문장(SajuReading).

- 외부 API·AI 를 부르지 않습니다. 같은 사주에는 늘 같은 풀이가 나옵니다(무작위 없음).
- 계산값은 읽기만 하고 바꾸지 않습니다. 이름·생년월일·출생 시각은 쓰지 않습니다.
- 규칙: docs/saju-reading-rules.md, 문구: persona/reading/content/*_content.py
"""

from ..engine.saju_analysis_types import SajuAnalysis
from .field_reading_builder import FieldReadingBuilder
from .letter_reading_builder import LetterReadingBuilder
from .luck_reading_builder import LuckReadingBuilder
from .personality_reading_builder import PersonalityReadingBuilder
from .reading_types import INTERACTION_KINDS, ReadingContext, SajuReading

READING_VERSION = "1.0.0"
GROUP_ORDER = ("peer", "output", "wealth", "officer", "resource")


class SajuReadingBuilder:

    def __init__(self):
        pass

    def build(self, analysis: SajuAnalysis) -> SajuReading:
        ctx = self.context(analysis)
        personality = PersonalityReadingBuilder()
        luck = LuckReadingBuilder()
        fields = FieldReadingBuilder()
        return SajuReading(
            reading_version=READING_VERSION,
            personality=personality.personality(ctx),
            lifetime=personality.lifetime(ctx),
            age_bands=luck.age_bands(ctx),
            years=luck.years(ctx),
            months=luck.months(ctx),
            fields=fields.fields(ctx),
            affinities=fields.affinities(ctx),
            letter=LetterReadingBuilder().letter(ctx),
        )

    @staticmethod
    def context(analysis: SajuAnalysis) -> ReadingContext:
        weights = analysis.strength.group_weights
        total = sum(weights.get(group, 0.0) for group in GROUP_ORDER)
        shares = {group: (weights.get(group, 0.0) / total * 100 if total else 0.0) for group in GROUP_ORDER}
        # 같은 비율이면 GROUP_ORDER 앞쪽을 고릅니다(결과가 늘 같게).
        dominant = max(GROUP_ORDER, key=lambda g: (shares[g], -GROUP_ORDER.index(g)))
        weakest = min(GROUP_ORDER, key=lambda g: (shares[g], GROUP_ORDER.index(g)))
        lucky = list(analysis.useful_god.lucky_elements) or list(analysis.elements.weakest)
        return ReadingContext(
            analysis=analysis,
            seed="-".join(str(p.pillar.index) for p in analysis.pillars),
            group_shares=shares,
            dominant_group=dominant,
            weakest_group=weakest,
            sinsal_codes=frozenset(item.code for item in [*analysis.nobles, *analysis.sinsal]),
            natal_kinds=frozenset(INTERACTION_KINDS[i.category] for i in analysis.interactions if i.category in INTERACTION_KINDS),
            month_pillar=next((p for p in analysis.pillars if p.key == "month"), None),
            lucky_elements=lucky,
            caution_elements=list(analysis.useful_god.caution_elements),
        )
