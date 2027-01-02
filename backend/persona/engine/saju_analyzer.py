"""사주 상세 분석 진입점: ManseryeokResult(4주) + 성별 + 기준일 → SajuAnalysis. 규칙: docs/saju-analysis-rules.md

- 출생 시간 미상이면 시주를 만들지 않으며(추정·임의 생성 금지), 시주가 필요한 항목은 있는 기둥만으로 계산합니다.
- today(기준일)는 인자로 받습니다. 없으면 세운·월운은 비우고 연령대 timeline 은 unknown 입니다.
- 세운·월운 기본 범위: 기준일의 양력 연도와 다음 해(각 사주 연도의 12개월).
"""

from datetime import date

from .age_band_builder import AgeBandBuilder
from .element_compatibility_analyzer import ElementCompatibilityAnalyzer
from .element_table import ELEMENTS, ElementTable
from .five_element_analyzer import FiveElementAnalyzer
from .ganji_table import STEMS
from .interaction_detector import InteractionDetector
from .luck_cycle_calculator import LuckCycleCalculator
from .lucky_info_mapper import LuckyInfoMapper
from .manseryeok_types import ManseryeokInputError, ManseryeokResult, Pillar
from .saju_analysis_types import DayMaster, Gender, HiddenStem, PillarDetail, PillarKey, SajuAnalysis
from .sinsal_detector import SinsalDetector
from .strength_analyzer import StrengthAnalyzer
from .ten_god_calculator import TenGodCalculator
from .twelve_stage_calculator import TwelveStageCalculator
from .useful_god_selector import UsefulGodSelector

ANALYSIS_VERSION = "1.0.0"
GENDERS = ("female", "male")


class SajuAnalyzer:

    def __init__(self):
        self.elements = FiveElementAnalyzer()
        self.strength = StrengthAnalyzer()
        self.interactions = InteractionDetector()
        self.sinsal = SinsalDetector()
        self.useful_god = UsefulGodSelector()
        self.luck = LuckCycleCalculator()
        self.age_bands = AgeBandBuilder()
        self.compatibility = ElementCompatibilityAnalyzer()

    def analyze(self, result: ManseryeokResult, gender: Gender, today: date | None = None) -> SajuAnalysis:
        if gender not in GENDERS:
            raise ManseryeokInputError("invalid_gender", "성별은 female 또는 male 이어야 합니다(대운 방향 계산).")
        pillars = result.pillars
        day_stem = pillars.day.index % 10
        present = self.elements.present_pillars(pillars)
        positions = [(key, p.index % 10, p.index % 12) for key, p in present]

        elements = self.elements.analyze(pillars)
        strength = self.strength.assess(pillars)
        useful = self.useful_god.analyze(pillars, strength, elements)
        nobles, sinsal = self.sinsal.detect(positions)
        major = self.luck.major_luck(result, gender, positions, useful)

        annual, monthly, current = [], {}, None
        if today is not None:
            current = self.luck.saju_year_of(today)
            for year in (today.year, today.year + 1):
                if year >= result.solar_date.year:
                    annual.append(self.luck.annual_luck(year, result, positions, useful))
                    monthly[year] = self.luck.monthly_luck(year, result, positions, useful)

        notes = []
        if pillars.hour is None:
            notes.append("hour_unknown: 시주 없이 6글자로 분석했습니다. 시주 관련 신살·합충과 오행 비중은 포함되지 않습니다.")
        if major.start_age_approximate:
            notes.append("major_luck_start_approximate: 출생 시간을 몰라 정오 기준으로 대운수를 계산했습니다(±2개월).")

        return SajuAnalysis(
            analysis_version=ANALYSIS_VERSION,
            gender=gender,
            day_master=DayMaster(
                stem=pillars.day.stem,
                stem_hanja=pillars.day.stem_hanja,
                element=pillars.day.stem_element,
                yin_yang=pillars.day.stem_yin_yang,
            ),
            pillars=[self._pillar_detail(key, pillar, day_stem) for key, pillar in present],
            elements=elements,
            strength=strength,
            interactions=self.interactions.detect(positions),
            nobles=nobles,
            sinsal=sinsal,
            useful_god=useful,
            major_luck=major,
            annual_luck=annual,
            monthly_luck=monthly,
            current_saju_year=current,
            age_bands=self.age_bands.build(result.solar_date, pillars.month, major, useful, today),
            element_affinities=self.compatibility.affinities(day_stem, useful),
            lucky_info=LuckyInfoMapper.map(useful),
            notes=notes,
        )

    @staticmethod
    def _pillar_detail(key: PillarKey, pillar: Pillar, day_stem: int) -> PillarDetail:
        stem, branch = pillar.index % 10, pillar.index % 12
        return PillarDetail(
            key=key,
            pillar=pillar,
            stem_ten_god=None if key == "day" else TenGodCalculator.for_stem(day_stem, stem),
            branch_ten_god=TenGodCalculator.for_branch(day_stem, branch),
            hidden_stems=[
                HiddenStem(
                    stem=STEMS[hidden],
                    element=ELEMENTS[ElementTable.stem_element(hidden)],
                    weight=round(weight, 4),
                    ten_god=TenGodCalculator.for_stem(day_stem, hidden),
                )
                for hidden, weight in ElementTable.hidden_stem_weights(branch)
            ],
            twelve_stage=TwelveStageCalculator.stage(day_stem, branch),
            self_twelve_stage=TwelveStageCalculator.stage(stem, branch),
        )
