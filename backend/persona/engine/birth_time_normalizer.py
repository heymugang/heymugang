"""출생 시각 정규화: 한국 현지 벽시계 시각 → UTC 순간 · 당시 표준시.

- 시간대는 IANA tzdata 의 Asia/Seoul 을 씁니다. 1908 년 이전 지방평균시(+8:27:52), 1908~1911·1954~1961 년 UTC+8:30,
  1948~1951·1955~1960·1987~1988 년 서머타임이 반영되어 있습니다.
- 진태양시(경도·균시차) 보정은 하지 않습니다(기본 OFF, 추후 선택 기능).
- 서머타임 시작으로 건너뛴 시각(예: 1987-05-10 02:30)은 존재하지 않으므로 입력 오류로 처리합니다.
- 서머타임 종료로 두 번 나오는 시각(예: 1987-10-11 02:30)은 먼저 오는 서머타임 시각(fold=0)으로 보고 경고를 남깁니다.
"""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from .manseryeok_types import BirthMoment, ManseryeokInputError, ManseryeokWarning

KOREA_TZ = ZoneInfo("Asia/Seoul")


class BirthTimeNormalizer:

    def __init__(self):
        pass

    def normalize(self, solar_date: date, birth_time: time) -> tuple[BirthMoment, list[ManseryeokWarning]]:
        naive = datetime.combine(solar_date, birth_time.replace(tzinfo=None, microsecond=0))
        first = naive.replace(tzinfo=KOREA_TZ, fold=0)
        second = naive.replace(tzinfo=KOREA_TZ, fold=1)
        warnings: list[ManseryeokWarning] = []

        # 건너뛴 시각: UTC 로 바꿨다가 되돌리면 다른 벽시계 시각이 됩니다.
        if first.astimezone(timezone.utc).astimezone(KOREA_TZ).replace(tzinfo=None) != naive:
            raise ManseryeokInputError(
                "nonexistent_local_time",
                "서머타임 시작으로 시계를 앞당겨 실제로 존재하지 않는 시각입니다. 출생 시각을 다시 확인해 주세요.",
            )
        if first.utcoffset() != second.utcoffset():
            warnings.append(
                ManseryeokWarning(
                    "ambiguous_local_time",
                    "서머타임 종료로 같은 시각이 두 번 있었던 때입니다. 먼저 온 서머타임 시각으로 계산했습니다.",
                )
            )

        offset = first.utcoffset() or timedelta(0)
        dst = first.dst() or timedelta(0)
        if dst:
            warnings.append(
                ManseryeokWarning("daylight_saving_applied", f"서머타임 기간이라 {int(dst.total_seconds() // 60)}분을 빼고 계산했습니다.")
            )
        if first.tzname() == "LMT":
            warnings.append(
                ManseryeokWarning("local_mean_time_era", "1908년 4월 이전은 표준시가 없어 서울 지방평균시(+8:27:52)로 계산했습니다.")
            )
        moment = BirthMoment(
            local_datetime=first,
            utc_datetime=first.astimezone(timezone.utc),
            utc_offset_minutes=round(offset.total_seconds() / 60),
            dst_minutes=round(dst.total_seconds() / 60),
            standard_datetime=naive - dst,
        )
        return moment, warnings
