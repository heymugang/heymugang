import json
from pathlib import Path
from typing import Any, NamedTuple

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[3] / "data"  # seoul/data (adapter/outbound/repository 기준)
# 서울시 25개 자치구 경계(KOSTAT 2013, southkorea/seoul-maps 단순화본). 출처·라이선스: data/README.md
DISTRICT_GEOJSON_FILE = "seoul_municipalities_geo_simple.json"
DISTRICT_GEOJSON_SOURCE = "KOSTAT 2013 센서스용 행정구역경계 · southkorea/seoul-maps (Apache v2.0)"


class DataSource(NamedTuple):
    file_name: str
    reference_date: str
    source_url: str


# 원본 파일과 출처: backend/spokes/workspace/seoul/data/README.md 와 같습니다.
SOURCES: dict[str, DataSource] = {
    "cctv": DataSource(
        "cctv_in_seoul.xlsx", "2026-06-30",
        "https://data.seoul.go.kr/dataList/OA-21097/F/1/datasetView.do",
    ),
    "crime": DataSource(
        "crime_in_seoul.csv", "2025-12-31",
        "https://www.data.go.kr/data/15054738/fileData.do",
    ),
    "population": DataSource(
        "pop_in_seoul.csv", "2025-12-31",
        "https://data.seoul.go.kr/bsp/wgs/dataView/data300View/108.do",
    ),
}


class CctvDataHandler:
    """Infrastructure: data/ 원본 파일을 원본 컬럼명 그대로 읽기만 합니다. 정제·매핑은 Service 가 합니다."""

    def read_cctv(self) -> pd.DataFrame:
        # 1~2행은 제목·단위, 3행이 머리글입니다.
        return pd.read_excel(DATA_DIR / SOURCES["cctv"].file_name, header=2, engine="openpyxl")

    def read_crime(self) -> pd.DataFrame:
        return pd.read_csv(DATA_DIR / SOURCES["crime"].file_name, encoding="cp949")

    def read_district_geojson(self) -> dict[str, Any]:
        with (DATA_DIR / DISTRICT_GEOJSON_FILE).open(encoding="utf-8") as file:
            return json.load(file)

    def read_population(self) -> pd.DataFrame:
        # 2행은 영문 컬럼 코드(stats_yr, sigungu_nm …)라 건너뜁니다.
        return pd.read_csv(
            DATA_DIR / SOURCES["population"].file_name,
            encoding="utf-8-sig", skiprows=[1], dtype={"행정동코드": str},
        )
