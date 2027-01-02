"""만세력 계산 진입점: 출생 정보(양력/음력·윤달·시각) → 양력·음력 날짜, 정규화 시각, 사주 4주, 전후 절기, 경고.

규칙 문서: docs/saju-manseryeok-rules.md. 이 모듈은 네트워크·DB·현재 시각에 의존하지 않습니다(today 는 인자로 받음).
"""

from datetime import date, datetime, time, timedelta, timezone

from .birth_time_normalizer import KOREA_TZ, BirthTimeNormalizer
from .lunar_calendar_converter import LunarCalendarConverter
from .manseryeok_types import (
    FourPillars,
    ManseryeokInput,
    ManseryeokInputError,
    ManseryeokResult,
    ManseryeokWarning,
    SolarTerm,
)
from .pillar_calculator import PillarCalculator
from .solar_term_calculator import SolarTermCalculator

ENGINE_VERSION = "1.0.0"
IPCHUN_INDEX = 2
SOLAR_TERM_BOUNDARY = timedelta(hours=2)
HOUR_BOUNDARY_MINUTES = 5
ZI_HOUR_RULES = ("unified", "split")
KST_LABEL = timezone(timedelta(hours=9))


class ManseryeokCalculator:

    def __init__(self):
        self.lunar = LunarCalendarConverter()
        self.terms = SolarTermCalculator()
        self.normalizer = BirthTimeNormalizer()
        self.pillars = PillarCalculator()

    def calculate(self, data: ManseryeokInput, today: date | None = None) -> ManseryeokResult:
        if data.zi_hour_rule not in ZI_HOUR_RULES:
            raise ManseryeokInputError("invalid_zi_hour_rule", "자시 기준은 unified 또는 split 이어야 합니다.")
        solar = self._solar_date(data)
        if today is not None and solar > today:
            raise ManseryeokInputError("future_date", "미래 날짜는 계산할 수 없습니다.")
        lunar = self.lunar.solar_to_lunar(solar)
        warnings: list[ManseryeokWarning] = []

        if data.birth_time is None:
            instant = datetime.combine(solar, time(12), tzinfo=KOREA_TZ).astimezone(timezone.utc)
            moment = None
            pillar_day = solar
            hour_pillar = None
            warnings.append(ManseryeokWarning("birth_time_unknown", "출생 시간을 몰라 시주 없이 연·월·일주만 계산했습니다."))
        else:
            moment, time_warnings = self.normalizer.normalize(solar, data.birth_time)
            warnings.extend(time_warnings)
            instant = moment.utc_datetime
            standard = moment.standard_datetime
            branch = self.pillars.hour_branch(standard.hour)
            next_day = standard.date() + timedelta(days=1)
            if standard.hour == 23:
                # 23시대 자시: 시간(時干)은 두 규칙 모두 다음 날 일간 기준, 일주만 규칙에 따라 다릅니다.
                pillar_day = next_day if data.zi_hour_rule == "unified" else standard.date()
                hour_pillar = self.pillars.hour_pillar(self.pillars.day_pillar(next_day).index % 10, branch)
            else:
                pillar_day = standard.date()
                hour_pillar = self.pillars.hour_pillar(self.pillars.day_pillar(pillar_day).index % 10, branch)
            warnings.extend(self._time_warnings(standard, data, solar))

        ipchun = self.terms.terms_for_year(instant.year)[IPCHUN_INDEX]
        saju_year = self.pillars.saju_year(instant, ipchun.instant_utc)
        previous_jeol, next_jeol = self.terms.jeol_terms_around(instant)
        warnings.extend(self._term_warnings(instant, solar, previous_jeol, next_jeol, moment is not None))

        return ManseryeokResult(
            engine_version=ENGINE_VERSION,
            solar_date=solar,
            lunar_date=lunar,
            birth_time=data.birth_time,
            hour_known=data.birth_time is not None,
            moment=moment,
            zi_hour_rule=data.zi_hour_rule,
            pillar_day_date=pillar_day,
            pillars=FourPillars(
                year=self.pillars.year_pillar(saju_year),
                month=self.pillars.month_pillar(saju_year, previous_jeol),
                day=self.pillars.day_pillar(pillar_day),
                hour=hour_pillar,
            ),
            previous_jeol=previous_jeol,
            next_jeol=next_jeol,
            warnings=warnings,
        )

    # ---------- 내부 ----------

    def _solar_date(self, data: ManseryeokInput) -> date:
        if data.calendar_type == "lunar":
            return self.lunar.lunar_to_solar(data.year, data.month, data.day, data.is_leap_month)
        if data.calendar_type != "solar":
            raise ManseryeokInputError("invalid_calendar_type", "calendar_type 은 solar 또는 lunar 이어야 합니다.")
        if data.is_leap_month:
            raise ManseryeokInputError("leap_month_requires_lunar", "윤달은 음력 날짜에만 지정할 수 있습니다.")
        try:
            solar = date(data.year, data.month, data.day)
        except ValueError:
            raise ManseryeokInputError("invalid_solar_date", "존재하지 않는 양력 날짜입니다.") from None
        first, last = self.lunar.supported_range()
        if not first <= solar <= last:
            raise ManseryeokInputError("out_of_range", f"지원 범위({first.isoformat()}~{last.isoformat()}) 밖의 날짜입니다.")
        return solar

    @staticmethod
    def _time_warnings(standard: datetime, data: ManseryeokInput, solar: date) -> list[ManseryeokWarning]:
        warnings = []
        if standard.date() != solar:
            warnings.append(
                ManseryeokWarning("standard_time_date_changed", "서머타임을 빼면 표준시로 전날이 되어 전날 기준으로 일·시주를 계산했습니다.")
            )
        if standard.hour in (23, 0):
            rule = (
                "23시부터 다음 날 일주로 보는 기준(통자시)"
                if data.zi_hour_rule == "unified"
                else "23시대는 당일 일주·다음 날 자시로 보는 기준(야자시)"
            )
            warnings.append(ManseryeokWarning("zi_hour", f"자시(23:00~00:59) 출생입니다. {rule}으로 계산했습니다."))
        minute_of_block = (standard.hour + 1) % 2 * 60 + standard.minute  # 시지 구간(2시간) 안에서의 분
        if minute_of_block < HOUR_BOUNDARY_MINUTES or minute_of_block >= 120 - HOUR_BOUNDARY_MINUTES:
            warnings.append(ManseryeokWarning("near_hour_boundary", "시주가 바뀌는 경계 시각 근처입니다. 출생 시각을 확인해 주세요."))
        return warnings

    @staticmethod
    def _term_warnings(
        instant: datetime, solar: date, previous_jeol: SolarTerm, next_jeol: SolarTerm, hour_known: bool
    ) -> list[ManseryeokWarning]:
        warnings = []
        for term in (previous_jeol, next_jeol):
            local = term.instant_utc.astimezone(KOREA_TZ)
            label = f"{term.name}({local.astimezone(KST_LABEL):%Y-%m-%d %H:%M} KST)"
            if hour_known and abs(term.instant_utc - instant) < SOLAR_TERM_BOUNDARY:
                warnings.append(
                    ManseryeokWarning("near_solar_term_boundary", f"{label} 전후 2시간 안의 출생이라 월주(입춘이면 연주)가 바뀌는 경계입니다.")
                )
            elif not hour_known and local.date() == solar:
                warnings.append(
                    ManseryeokWarning(
                        "solar_term_on_birth_date", f"출생일에 {label}이 있어 출생 시각에 따라 월주(입춘이면 연주)가 달라질 수 있습니다. 정오 기준으로 계산했습니다."
                    )
                )
        return warnings
