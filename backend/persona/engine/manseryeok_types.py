"""만세력 엔진의 입력·출력 자료형. 엔진은 FastAPI·DB·네트워크에 의존하지 않으며, API 응답(Pydantic)으로의 매핑은 Service 계층이 맡습니다."""

from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Literal

CalendarType = Literal["solar", "lunar"]
# 자시(23:00~00:59) 날짜 변경 기준. 자세한 규칙: docs/saju-manseryeok-rules.md
#  - "unified": 23:00 부터 다음 날 일주(통자시, 기본값)
#  - "split"  : 23:00~23:59 는 당일 일주 + 다음 날 기준 자시(야자시), 00:00~00:59 는 다음 날 일주(조자시)
ZiHourRule = Literal["unified", "split"]
YinYang = Literal["yang", "yin"]


class ManseryeokInputError(ValueError):
    """잘못된 출생 정보(없는 음력 날짜, 지원 범위 밖, 서머타임으로 존재하지 않는 시각 등). API 에서는 422 로 바꿉니다."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Pillar:
    index: int  # 60갑자 인덱스(0=갑자 … 59=계해)
    stem: str
    branch: str
    stem_hanja: str
    branch_hanja: str
    stem_element: str
    branch_element: str
    stem_yin_yang: YinYang
    branch_yin_yang: YinYang

    @property
    def name(self) -> str:
        return self.stem + self.branch


@dataclass(frozen=True)
class LunarDate:
    year: int
    month: int
    day: int
    is_leap_month: bool
    month_days: int  # 그 음력 달의 일수(29 또는 30)


@dataclass(frozen=True)
class SolarTerm:
    index: int  # 0=소한 … 23=동지 (양력 연도 안의 순서)
    name: str
    name_hanja: str
    longitude: int  # 태양 황경(도)
    is_jeol: bool  # 월의 시작이 되는 '절'(입춘·경칩 …)이면 True, '중기'면 False
    instant_utc: datetime


@dataclass(frozen=True)
class BirthMoment:
    """출생 시각 정규화 결과(한국 현지 시각 기준, 진태양시 보정 없음)."""

    local_datetime: datetime  # Asia/Seoul 벽시계 시각(aware)
    utc_datetime: datetime
    utc_offset_minutes: int  # 당시 법정 표준시 + 서머타임(예: 540, 510, 600, 570)
    dst_minutes: int  # 서머타임 적용분(0 또는 60)
    standard_datetime: datetime  # 서머타임을 뺀 당시 표준시(naive). 시주·일주 판단 기준


@dataclass(frozen=True)
class ManseryeokInput:
    calendar_type: CalendarType
    # 출생 연·월·일. 음력 2월 30일처럼 양력 date 로 표현할 수 없는 값이 있어 정수로 받습니다.
    year: int
    month: int
    day: int
    birth_time: time | None = None  # None = 출생 시간 미상
    is_leap_month: bool = False  # 음력일 때만 의미가 있습니다.
    zi_hour_rule: ZiHourRule = "unified"


@dataclass(frozen=True)
class ManseryeokWarning:
    code: str
    message: str


@dataclass(frozen=True)
class FourPillars:
    year: Pillar
    month: Pillar
    day: Pillar
    hour: Pillar | None  # 출생 시간 미상이면 None


@dataclass(frozen=True)
class ManseryeokResult:
    engine_version: str
    solar_date: date  # 양력 출생일(현지 달력 날짜)
    lunar_date: LunarDate
    birth_time: time | None
    hour_known: bool
    moment: BirthMoment | None  # 시간 미상이면 None
    zi_hour_rule: ZiHourRule
    pillar_day_date: date  # 일주를 정한 날짜(통자시 23시 출생이면 다음 날)
    pillars: FourPillars
    previous_jeol: SolarTerm  # 출생 직전 절(월주 기준), 대운수 계산용
    next_jeol: SolarTerm  # 출생 직후 절
    warnings: list[ManseryeokWarning] = field(default_factory=list)
