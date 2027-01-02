"""한국 음력 ↔ 양력 변환기. KASI 음양력 데이터에서 만든 음력 달 목록(data/kasi_lunar_months_1900_2050.json)만 읽으며
실행 중 외부 API 를 호출하지 않습니다. 표 생성: backend/scripts/saju_lunar_table_builder.py
"""

import bisect
import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from .manseryeok_types import LunarDate, ManseryeokInputError

TABLE_PATH = Path(__file__).resolve().parent / "data" / "kasi_lunar_months_1900_2050.json"


class LunarCalendarConverter:

    def __init__(self):
        pass

    @staticmethod
    def supported_range() -> tuple[date, date]:
        table = _load_table()
        return table.first_solar, table.last_solar

    def solar_to_lunar(self, solar: date) -> LunarDate:
        table = _load_table()
        self._check_solar_range(solar, table)
        position = bisect.bisect_right(table.starts, solar) - 1
        start, year, month, leap, days = table.months[position]
        return LunarDate(year=year, month=month, day=(solar - start).days + 1, is_leap_month=leap, month_days=days)

    def lunar_to_solar(self, year: int, month: int, day: int, is_leap_month: bool = False) -> date:
        table = _load_table()
        entry = table.by_key.get((year, month, is_leap_month))
        if entry is None:
            if is_leap_month and (year, month, False) in table.by_key:
                raise ManseryeokInputError("leap_month_not_found", f"음력 {year}년에는 윤{month}월이 없습니다.")
            raise ManseryeokInputError("out_of_range", "지원 범위(양력 1900-01-01~2050-12-31) 밖의 음력 날짜입니다.")
        start, _, _, _, days = entry
        if not 1 <= day <= days:
            label = f"윤{month}" if is_leap_month else str(month)
            raise ManseryeokInputError("invalid_lunar_day", f"음력 {year}년 {label}월은 {days}일까지 있습니다.")
        solar = start + timedelta(days=day - 1)
        self._check_solar_range(solar, table)
        return solar

    @staticmethod
    def _check_solar_range(solar: date, table: "_LunarTable") -> None:
        if not table.first_solar <= solar <= table.last_solar:
            raise ManseryeokInputError(
                "out_of_range",
                f"지원 범위({table.first_solar.isoformat()}~{table.last_solar.isoformat()}) 밖의 날짜입니다.",
            )


class _LunarTable:
    def __init__(self, payload: dict):
        self.months = [
            (date.fromisoformat(start), year, month, bool(leap), days)
            for start, year, month, leap, days in payload["months"]
        ]
        self.starts = [m[0] for m in self.months]
        self.by_key = {(m[1], m[2], m[3]): m for m in self.months}
        first, last = payload["supported_solar_range"]
        self.first_solar = date.fromisoformat(first)
        self.last_solar = date.fromisoformat(last)


@lru_cache(maxsize=1)
def _load_table() -> _LunarTable:
    return _LunarTable(json.loads(TABLE_PATH.read_text(encoding="utf-8")))
