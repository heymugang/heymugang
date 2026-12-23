from functools import reduce
from typing import NamedTuple

import pandas as pd

from ...adapter.outbound.repository.cctv_data_handler import SOURCES, CctvDataHandler
from ..dtos.cctv_model import SourceDiagnosis
from ...domain.constants.district_constants import CRIME_TYPES, DISTRICTS, POLICE_STATION_DISTRICTS

CCTV_COLUMN = "2026.6월"
YEAR = 2025
CRIME_COLUMNS = [f"{code}_count" for code in dict.fromkeys(CRIME_TYPES.values())]
STAGES = {"발생": "occurrence", "검거": "arrest"}


class CctvDataset(NamedTuple):
    districts: pd.DataFrame  # 자치구 25행 병합 테이블
    crime_by_type: pd.DataFrame  # 자치구 × 죄종 125행
    sources: list[SourceDiagnosis]


class PreprocessService:
    """원본 → 자치구 25행 정제 테이블.

    필드명 변환(영문 snake_case), 필드 선별, 자료형 변환, 경찰서→자치구 집계를 여기서만 합니다.
    데이터가 기대와 다르면 기본값으로 넘어가지 않고 ValueError 로 실패합니다.
    """

    def __init__(self) -> None:
        self.handler = CctvDataHandler()

    def load_dataset(self) -> CctvDataset:
        """원본 3개를 정제한 뒤 자치구 기준으로 병합합니다."""
        cctv, cctv_diagnosis = self.cctv()
        crime_by_type, crime_diagnosis = self.crime_by_type()
        population, population_diagnosis = self.population()
        merged = self.merge(cctv, self.crime_by_district(crime_by_type), population)
        return CctvDataset(
            merged, crime_by_type, [cctv_diagnosis, crime_diagnosis, population_diagnosis],
        )

    @staticmethod
    def merge(*frames: pd.DataFrame) -> pd.DataFrame:
        """자치구 단위 테이블을 1:1 inner join 하고 25행·결측 없음을 검증합니다."""
        if not frames:
            raise ValueError("merge: 병합할 테이블이 없습니다.")
        merged = reduce(
            lambda left, right: left.merge(right, on="district", how="inner", validate="one_to_one"),
            frames,
        )
        if len(merged) != len(DISTRICTS) or merged.isna().any().any():
            raise ValueError(f"merge: 병합 결과가 {len(merged)}행이거나 결측이 있습니다.")
        order = {district: index for index, district in enumerate(DISTRICTS)}
        return merged.sort_values("district", key=lambda column: column.map(order)).reset_index(drop=True)

    def cctv(self) -> tuple[pd.DataFrame, SourceDiagnosis]:
        raw = self.handler.read_cctv()
        # 순번이 숫자인 행만 자치구입니다(계 행과 ※ 주석 행 제외).
        rows = raw[pd.to_numeric(raw["순번"], errors="coerce").notna()]
        frame = pd.DataFrame({
            "district": rows["구분"].str.strip(),
            "cctv_count": rows[CCTV_COLUMN],
        })
        return self._finish("cctv", raw, frame, ["district"])

    def crime(self) -> tuple[pd.DataFrame, SourceDiagnosis]:
        by_type, diagnosis = self.crime_by_type()
        return self.crime_by_district(by_type), diagnosis

    def crime_by_type(self) -> tuple[pd.DataFrame, SourceDiagnosis]:
        """자치구 × 죄종 125행: district, crime_type, occurrence_count, arrest_count."""
        raw = self.handler.read_crime()
        frame = pd.DataFrame({
            "police_station": raw["구분"].str.strip(),
            "crime_type": raw["죄종"].str.strip().map(CRIME_TYPES),
            "stage": raw["발생검거"].str.strip().map(STAGES),
            "count": raw["건수"],
        })
        if set(frame["police_station"]) != set(POLICE_STATION_DISTRICTS):
            raise ValueError("crime: 경찰서 목록이 매핑표(31개)와 다릅니다.")
        if frame["crime_type"].isna().any() or frame["stage"].isna().any():
            raise ValueError("crime: 알 수 없는 죄종 또는 발생검거 표기가 있습니다.")
        frame, diagnosis = self._finish(
            "crime", raw, frame, ["police_station", "crime_type", "stage"],
        )
        if len(frame) != len(POLICE_STATION_DISTRICTS) * len(CRIME_COLUMNS) * len(STAGES):
            raise ValueError("crime: 경찰서마다 5대 범죄의 발생·검거가 모두 있어야 합니다.")

        # 검거 > 발생인 값도 원본 그대로 합산합니다(EDA.md 3장).
        frame["district"] = frame["police_station"].map(POLICE_STATION_DISTRICTS)
        table = frame.pivot_table(
            index=["district", "crime_type"], columns="stage", values="count", aggfunc="sum",
        ).add_suffix("_count").reset_index()
        return table[["district", "crime_type", "occurrence_count", "arrest_count"]], diagnosis

    @staticmethod
    def crime_by_district(by_type: pd.DataFrame) -> pd.DataFrame:
        """자치구 25행: 죄종별 발생 건수, crime_count(발생 합계), arrest_count(검거 합계), police_stations."""
        counts = by_type.pivot(
            index="district", columns="crime_type", values="occurrence_count",
        ).add_suffix("_count")[CRIME_COLUMNS]
        counts["crime_count"] = counts.sum(axis=1)
        counts["arrest_count"] = by_type.groupby("district")["arrest_count"].sum()
        stations: dict[str, list[str]] = {}
        for station, district in POLICE_STATION_DISTRICTS.items():
            stations.setdefault(district, []).append(station)
        counts["police_stations"] = counts.index.map(lambda district: sorted(stations[district]))
        return counts.reset_index()

    def population(self) -> tuple[pd.DataFrame, SourceDiagnosis]:
        raw = self.handler.read_population()
        # 2025년 자치구 합계 행만 씁니다(서울 전체 합계 행과 동별 상세 행 제외).
        rows = raw[(raw["통계연도"] == YEAR) & (raw["동명"] == "계") & (raw["구명"] != "계")]
        frame = pd.DataFrame({
            "district": rows["구명"].str.strip(),
            "population": rows["인구수"],
        })
        return self._finish("population", raw, frame, ["district"])

    @staticmethod
    def _finish(
        source: str, raw: pd.DataFrame, frame: pd.DataFrame, keys: list[str],
    ) -> tuple[pd.DataFrame, SourceDiagnosis]:
        """결측·중복을 진단하고, 있으면 실패합니다. 통과하면 숫자 컬럼을 int 로 바꿉니다."""
        missing = int(frame.isna().sum().sum())
        duplicates = int(frame.duplicated(keys).sum())
        if missing or duplicates:
            raise ValueError(f"{source}: 결측 {missing}개, 키 중복 {duplicates}개")
        if "district" in frame and set(frame["district"]) != set(DISTRICTS):
            raise ValueError(f"{source}: 자치구 목록이 25개 자치구와 다릅니다.")

        numeric = frame.select_dtypes("number").columns
        frame = frame.astype({column: int for column in numeric}).reset_index(drop=True)
        meta = SOURCES[source]
        return frame, SourceDiagnosis(
            source=source,
            file_name=meta.file_name,
            reference_date=meta.reference_date,
            source_url=meta.source_url,
            raw_row_count=len(raw),
            used_row_count=len(frame),
            missing_count=missing,
            duplicate_count=duplicates,
        )
