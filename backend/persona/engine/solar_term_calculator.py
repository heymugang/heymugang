"""24절기 시각 계산기(외부 라이브러리·네트워크 없음).

- 태양의 겉보기 황경(apparent geocentric longitude)이 15° 배수가 되는 순간을 구합니다.
- 지구 일심 황경: VSOP87 축약 급수(J. Meeus, "Astronomical Algorithms" 2판, 32장·부록 III 의 지구 L0~L5 항)
- 보정: FK5 변환(-0.09033"), 장동(Meeus 22장 저정밀식, 약 0.5" 이내), 광행차(-20.4898"/R, R≈1 AU 근사)
- 역학시(TT) → 세계시(UT): ΔT 다항식(Espenak & Meeus, NASA Five Millennium Canon)
- 정확도 목표: 1900~2100 년 절기 시각 ±2분 이내(황경 1" ≈ 24초). 검증: persona/test_manseryeok_solar_terms.py
"""

import math
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from .manseryeok_types import ManseryeokInputError, SolarTerm

J2000 = 2451545.0
_J2000_UTC = datetime(2000, 1, 1, 12, tzinfo=timezone.utc)
SUPPORTED_YEARS = (1860, 2150)

# 양력 연도 안의 순서(0=소한 285° … 23=동지 270°). 짝수 인덱스가 월의 시작인 '절'입니다.
TERM_NAMES = (
    ("소한", "小寒"), ("대한", "大寒"), ("입춘", "立春"), ("우수", "雨水"), ("경칩", "驚蟄"), ("춘분", "春分"),
    ("청명", "淸明"), ("곡우", "穀雨"), ("입하", "立夏"), ("소만", "小滿"), ("망종", "芒種"), ("하지", "夏至"),
    ("소서", "小暑"), ("대서", "大暑"), ("입추", "立秋"), ("처서", "處暑"), ("백로", "白露"), ("추분", "秋分"),
    ("한로", "寒露"), ("상강", "霜降"), ("입동", "立冬"), ("소설", "小雪"), ("대설", "大雪"), ("동지", "冬至"),
)

# VSOP87 지구 일심 황경 L 항: (A, B, C) → A·cos(B + C·τ), 단위 1e-8 rad, τ = J2000 기준 율리우스 천년
_L0 = (
    (175347046, 0, 0), (3341656, 4.6692568, 6283.07585), (34894, 4.6261, 12566.1517),
    (3497, 2.7441, 5753.3849), (3418, 2.8289, 3.5231), (3136, 3.6277, 77713.7715),
    (2676, 4.4181, 7860.4194), (2343, 6.1352, 3930.2097), (1324, 0.7425, 11506.7698),
    (1273, 2.0371, 529.691), (1199, 1.1096, 1577.3435), (990, 5.233, 5884.927),
    (902, 2.045, 26.298), (857, 3.508, 398.149), (780, 1.179, 5223.694),
    (753, 2.533, 5507.553), (505, 4.583, 18849.228), (492, 4.205, 775.523),
    (357, 2.92, 0.067), (317, 5.849, 11790.629), (284, 1.899, 796.298),
    (271, 0.315, 10977.079), (243, 0.345, 5486.778), (206, 4.806, 2544.314),
    (205, 1.869, 5573.143), (202, 2.458, 6069.777), (156, 0.833, 213.299),
    (132, 3.411, 2942.463), (126, 1.083, 20.775), (115, 0.645, 0.98),
    (103, 0.636, 4694.003), (102, 0.976, 15720.839), (102, 4.267, 7.114),
    (99, 6.21, 2146.17), (98, 0.68, 155.42), (86, 5.98, 161000.69),
    (85, 1.3, 6275.96), (85, 3.67, 71430.7), (80, 1.81, 17260.15),
    (79, 3.04, 12036.46), (75, 1.76, 5088.63), (74, 3.5, 3154.69),
    (74, 4.68, 801.82), (70, 0.83, 9437.76), (62, 3.98, 8827.39),
    (61, 1.82, 7084.9), (57, 2.78, 6286.6), (56, 4.39, 14143.5),
    (56, 3.47, 6279.55), (52, 0.19, 12139.55), (52, 1.33, 1748.02),
    (51, 0.28, 5856.48), (49, 0.49, 1194.45), (41, 5.37, 8429.24),
    (41, 2.4, 19651.05), (39, 6.17, 10447.39), (37, 6.04, 10213.29),
    (37, 2.57, 1059.38), (36, 1.71, 2352.87), (36, 1.78, 6812.77),
    (33, 0.59, 17789.85), (30, 0.44, 83996.85), (30, 2.74, 1349.87),
    (25, 3.16, 4690.48),
)
_L1 = (
    (628331966747, 0, 0), (206059, 2.678235, 6283.07585), (4303, 2.6351, 12566.1517),
    (425, 1.59, 3.523), (119, 5.796, 26.298), (109, 2.966, 1577.344),
    (93, 2.59, 18849.23), (72, 1.14, 529.69), (68, 1.87, 398.15),
    (67, 4.41, 5507.55), (59, 2.89, 5223.69), (56, 2.17, 155.42),
    (45, 0.4, 796.3), (36, 0.47, 775.52), (29, 2.65, 7.11),
    (21, 5.34, 0.98), (19, 1.85, 5486.78), (19, 4.97, 213.3),
    (17, 2.99, 6275.96), (16, 0.03, 2544.31), (16, 1.43, 2146.17),
    (15, 1.21, 10977.08), (12, 2.83, 1748.02), (12, 3.26, 5088.63),
    (12, 5.27, 1194.45), (12, 2.08, 4694), (11, 0.77, 553.57),
    (10, 1.3, 6286.6), (10, 4.24, 1349.87), (9, 2.7, 242.73),
    (9, 5.64, 951.72), (8, 5.3, 2352.87), (6, 2.65, 9437.76),
    (6, 4.67, 4690.48),
)
_L2 = (
    (52919, 0, 0), (8720, 1.0721, 6283.0758), (309, 0.867, 12566.152),
    (27, 0.05, 3.52), (16, 5.19, 26.3), (16, 3.68, 155.42),
    (10, 0.76, 18849.23), (9, 2.06, 77713.77), (7, 0.83, 775.52),
    (5, 4.66, 1577.34), (4, 1.03, 7.11), (4, 3.44, 5573.14),
    (3, 5.14, 796.3), (3, 6.05, 5507.55), (3, 1.19, 242.73),
    (3, 6.12, 529.69), (3, 0.31, 398.15), (3, 2.28, 553.57),
    (2, 4.38, 5223.69), (2, 3.75, 0.98),
)
_L3 = (
    (289, 5.844, 6283.076), (35, 0, 0), (17, 5.49, 12566.15),
    (3, 5.2, 155.42), (1, 4.72, 3.52), (1, 5.3, 18849.23), (1, 5.97, 242.73),
)
_L4 = ((114, 3.142, 0), (8, 4.13, 6283.08), (1, 3.84, 12566.15))
_L5 = ((1, 3.14, 0),)
_L_SERIES = (_L0, _L1, _L2, _L3, _L4, _L5)

_ARCSEC = 1 / 3600


class SolarTermCalculator:

    def __init__(self):
        pass

    # ---------- 공개 API ----------

    def terms_for_year(self, year: int) -> tuple[SolarTerm, ...]:
        """양력 year 년의 24절기(소한~동지)를 시간순으로 반환합니다."""
        return _terms_for_year(year)

    def jeol_terms_around(self, instant_utc: datetime) -> tuple[SolarTerm, SolarTerm]:
        """instant 직전(같은 시각 포함)의 '절'과 직후의 '절'을 반환합니다. 월주·대운 기준."""
        year = instant_utc.year
        jeols = [t for y in (year - 1, year, year + 1) for t in _terms_for_year(y) if t.is_jeol]
        previous = [t for t in jeols if t.instant_utc <= instant_utc]
        following = [t for t in jeols if t.instant_utc > instant_utc]
        return previous[-1], following[0]

    @staticmethod
    def apparent_solar_longitude(jde: float) -> float:
        """역학시 율리우스일(JDE)의 태양 겉보기 황경(도, 0~360)."""
        tau = (jde - J2000) / 365250
        heliocentric = sum(
            sum(a * math.cos(b + c * tau) for a, b, c in series) * tau**power
            for power, series in enumerate(_L_SERIES)
        ) / 1e8
        geometric = math.degrees(heliocentric) + 180 - 0.09033 * _ARCSEC
        t = tau * 10  # 율리우스 세기
        omega = math.radians(125.04452 - 1934.136261 * t)
        sun_mean = math.radians(280.4665 + 36000.7698 * t)
        moon_mean = math.radians(218.3165 + 481267.8813 * t)
        nutation = (
            -17.20 * math.sin(omega) - 1.32 * math.sin(2 * sun_mean)
            - 0.23 * math.sin(2 * moon_mean) + 0.21 * math.sin(2 * omega)
        ) * _ARCSEC
        aberration = -20.4898 * _ARCSEC
        return (geometric + nutation + aberration) % 360

    @staticmethod
    def delta_t_seconds(year_fraction: float) -> float:
        """ΔT = TT - UT (초). Espenak & Meeus 다항식, 1860~2150 년."""
        y = year_fraction
        if y < 1900:
            t = y - 1860
            return 7.62 + 0.5737 * t - 0.251754 * t**2 + 0.01680668 * t**3 - 0.0004473624 * t**4 + t**5 / 233174
        if y < 1920:
            t = y - 1900
            return -2.79 + 1.494119 * t - 0.0598939 * t**2 + 0.0061966 * t**3 - 0.000197 * t**4
        if y < 1941:
            t = y - 1920
            return 21.20 + 0.84493 * t - 0.076100 * t**2 + 0.0020936 * t**3
        if y < 1961:
            t = y - 1950
            return 29.07 + 0.407 * t - t**2 / 233 + t**3 / 2547
        if y < 1986:
            t = y - 1975
            return 45.45 + 1.067 * t - t**2 / 260 - t**3 / 718
        if y < 2005:
            t = y - 2000
            return (
                63.86 + 0.3345 * t - 0.060374 * t**2 + 0.0017275 * t**3
                + 0.000651814 * t**4 + 0.00002373599 * t**5
            )
        if y < 2050:
            t = y - 2000
            return 62.92 + 0.32217 * t + 0.005589 * t**2
        return -20 + 32 * ((y - 1820) / 100) ** 2 - 0.5628 * (2150 - y)

    @staticmethod
    def jd_to_utc(jd_ut: float) -> datetime:
        return _J2000_UTC + timedelta(days=jd_ut - J2000)

    @staticmethod
    def utc_to_jd(instant: datetime) -> float:
        return J2000 + (instant - _J2000_UTC) / timedelta(days=1)

    # ---------- 내부 계산 ----------

    def _solve_instant(self, year: int, longitude: int) -> datetime:
        # 초기값: 평균 태양 운동(1년 = 365.2422일, 1월 1.5일 ≈ 황경 280.46°)
        days_from_jan = ((longitude - 280.46) % 360) / 360 * 365.2422
        jde = J2000 + 365.2422 * (year - 2000) + days_from_jan
        for _ in range(50):
            diff = (longitude - self.apparent_solar_longitude(jde) + 180) % 360 - 180
            jde += diff * 365.2422 / 360
            if abs(diff) < 1e-8:
                break
        year_fraction = year + days_from_jan / 365.2422
        jd_ut = jde - self.delta_t_seconds(year_fraction) / 86400
        # 초 단위 이하는 의미가 없어 초로 반올림합니다.
        return self.jd_to_utc(jd_ut).replace(microsecond=0) + timedelta(
            seconds=round(self.jd_to_utc(jd_ut).microsecond / 1e6)
        )


@lru_cache(maxsize=512)
def _terms_for_year(year: int) -> tuple[SolarTerm, ...]:
    if not SUPPORTED_YEARS[0] <= year <= SUPPORTED_YEARS[1]:
        raise ManseryeokInputError("out_of_range", f"절기 계산 지원 범위({SUPPORTED_YEARS[0]}~{SUPPORTED_YEARS[1]}년)를 벗어났습니다.")
    calculator = SolarTermCalculator()
    terms = []
    for index, (name, hanja) in enumerate(TERM_NAMES):
        longitude = (285 + 15 * index) % 360
        terms.append(
            SolarTerm(
                index=index,
                name=name,
                name_hanja=hanja,
                longitude=longitude,
                is_jeol=index % 2 == 0,
                instant_utc=calculator._solve_instant(year, longitude),
            )
        )
    return tuple(terms)
