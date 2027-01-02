"""POST /saju/chart: 만세력 엔진 + 상세 분석 엔진 결과를 API 응답으로 바꿉니다.

- 외부 API 를 부르지 않습니다(음력표·절기는 엔진 내장 데이터와 계산).
- 출생 정보·결과는 저장하지 않고 로그에도 남기지 않습니다. 요청 현황에는 요청 ID·시간·상태만 기록합니다(SajuRequestService).
- 출생 시간 미상이면 시주를 만들지 않습니다(엔진 규칙).
- 풀이 문장(reading)은 계산 결과로 규칙 기반 빌더가 만듭니다(persona/reading). 외부 AI 를 쓰지 않습니다.
"""

from datetime import date, datetime

from fastapi import HTTPException

from ..engine.birth_time_normalizer import KOREA_TZ
from ..engine.manseryeok_calculator import ManseryeokCalculator
from ..engine.manseryeok_types import ManseryeokInput, ManseryeokInputError
from ..engine.saju_analyzer import SajuAnalyzer
from ..model.saju_chart_model import (
    ChartAgeBand,
    ChartAnnualLuck,
    ChartDayMaster,
    ChartElementAffinity,
    ChartElementBalance,
    ChartInteraction,
    ChartLuckyInfo,
    ChartLunarDate,
    ChartMajorLuck,
    ChartMessage,
    ChartMonthlyLuck,
    ChartMonthlyLuckYear,
    ChartPillarDetail,
    ChartReading,
    ChartSinsal,
    ChartStrength,
    ChartUsefulGod,
    SajuChartRequest,
    SajuChartResponse,
)
from ..reading.saju_reading_builder import SajuReadingBuilder
from .saju_request_service import SajuRequestService


class SajuChartService:

    def __init__(self):
        pass

    async def create_chart(self, request: SajuChartRequest, today: date | None = None) -> SajuChartResponse:
        requests = SajuRequestService()
        request_id = await requests.start_request()
        try:
            chart = self.calculate(request, today)
        except Exception:
            await requests.finish_request(request_id, succeeded=False)
            raise
        await requests.finish_request(request_id, succeeded=True)
        return chart

    def calculate(self, request: SajuChartRequest, today: date | None = None) -> SajuChartResponse:
        reference = today or datetime.now(KOREA_TZ).date()
        data = ManseryeokInput(
            calendar_type=request.calendar_type,
            year=request.birth_year,
            month=request.birth_month,
            day=request.birth_day,
            birth_time=request.birth_time.replace(second=0, microsecond=0, tzinfo=None) if request.birth_time else None,
            is_leap_month=request.is_leap_month,
            zi_hour_rule=request.zi_hour_rule,
        )
        try:
            result = ManseryeokCalculator().calculate(data, today=reference)
            analysis = SajuAnalyzer().analyze(result, request.gender, today=reference)
        except ManseryeokInputError as error:
            # 오류 문구에 입력한 연·월이 들어갈 수 있어(예: 음력 윤달 없음) 요청한 사용자에게만 돌려주고 로그에는 남기지 않습니다.
            raise HTTPException(400, error.message) from None

        return SajuChartResponse(
            engine_version=result.engine_version,
            analysis_version=analysis.analysis_version,
            calendar_type=request.calendar_type,
            gender=request.gender,
            solar_date=result.solar_date,
            lunar_date=ChartLunarDate.model_validate(result.lunar_date),
            birth_time=result.birth_time.strftime("%H:%M") if result.birth_time else None,
            hour_known=result.hour_known,
            zi_hour_rule=result.zi_hour_rule,
            pillar_day_date=result.pillar_day_date,
            reference_date=reference,
            day_master=ChartDayMaster.model_validate(analysis.day_master),
            pillars=[ChartPillarDetail.model_validate(p) for p in analysis.pillars],
            elements=ChartElementBalance.model_validate(analysis.elements),
            strength=ChartStrength.model_validate(analysis.strength),
            interactions=[ChartInteraction.model_validate(i) for i in analysis.interactions],
            nobles=[ChartSinsal.model_validate(s) for s in analysis.nobles],
            sinsal=[ChartSinsal.model_validate(s) for s in analysis.sinsal],
            useful_god=ChartUsefulGod.model_validate(analysis.useful_god),
            major_luck=ChartMajorLuck.model_validate(analysis.major_luck),
            current_major_luck_order=next(
                (c.order for c in analysis.major_luck.cycles if c.start_date <= reference <= c.end_date), None
            ),
            annual_luck=[ChartAnnualLuck.model_validate(a) for a in analysis.annual_luck],
            monthly_luck=[
                ChartMonthlyLuckYear(saju_year=year, months=[ChartMonthlyLuck.model_validate(m) for m in months])
                for year, months in sorted(analysis.monthly_luck.items())
            ],
            current_saju_year=analysis.current_saju_year,
            age_bands=[ChartAgeBand.model_validate(b) for b in analysis.age_bands],
            element_affinities=[ChartElementAffinity.model_validate(a) for a in analysis.element_affinities],
            lucky_info=ChartLuckyInfo.model_validate(analysis.lucky_info),
            warnings=[ChartMessage(code=w.code, message=w.message) for w in result.warnings],
            notes=[self._note(note) for note in analysis.notes],
            reading=ChartReading.model_validate(SajuReadingBuilder().build(analysis)),
        )

    @staticmethod
    def _note(note: str) -> ChartMessage:
        code, _, message = note.partition(": ")
        return ChartMessage(code=code, message=message or code)
