"""만수도령의 편지: 일간 이미지 × 강약 × 지금 연령대 흐름 × 올해 세운 × 도움 오행을 만수도령 말투로 엮습니다."""

from .content.letter_content import LETTER_BAND, LETTER_CLOSING, LETTER_OPENING, LETTER_USEFUL, LETTER_YEAR
from .content.luck_content import TEN_GOD_LUCK
from .content.personality_content import DAY_MASTER_PROFILES, STRENGTH_TEXT, USEFUL_ELEMENT_ACTIVITY
from .reading_text_helper import ReadingTextHelper
from .reading_types import LetterReading, ReadingContext


class LetterReadingBuilder:

    def __init__(self):
        pass

    def letter(self, ctx: ReadingContext) -> LetterReading:
        analysis = ctx.analysis
        text = ReadingTextHelper()
        profile = DAY_MASTER_PROFILES[analysis.day_master.stem]

        paragraphs = [
            f"{text.pick(LETTER_OPENING, ctx.seed, 'letter_opening')} {profile.letter}",
            STRENGTH_TEXT[analysis.strength.level]["letter"],
        ]

        band = next((b for b in analysis.age_bands if b.timeline == "current" and b.coverage_complete), None)
        if band is not None:
            key = "even"
            if band.favorable_years > band.caution_years:
                key = "good"
            elif band.caution_years > band.favorable_years:
                key = "caution"
            paragraphs.append(LETTER_BAND[key].format(decade=band.decade))

        if analysis.annual_luck:
            luck = analysis.annual_luck[0].luck
            pillar = f"{luck.pillar.name}({luck.pillar.stem_hanja}{luck.pillar.branch_hanja})"
            paragraphs.append(LETTER_YEAR.format(year=analysis.annual_luck[0].year, pillar=pillar, line=TEN_GOD_LUCK[luck.stem_ten_god.code].letter))

        activity = text.particle(USEFUL_ELEMENT_ACTIVITY[ctx.lucky_elements[0]], "을/를")
        paragraphs.append(LETTER_USEFUL.format(elements=text.element_list(ctx.lucky_elements), activity=activity))

        return LetterReading(paragraphs=paragraphs, closing=text.pick(LETTER_CLOSING, ctx.seed, "letter_closing"))
