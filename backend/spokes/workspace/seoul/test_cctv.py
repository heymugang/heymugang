import pandas as pd
import pytest

from backend.spokes.workspace.seoul.domain.constants.district_constants import DISTRICTS, POLICE_STATION_DISTRICTS
from backend.spokes.workspace.seoul.use_cases.services.cctv_service import CctvService
from backend.spokes.workspace.seoul.use_cases.services.preprocess_service import PreprocessService


# 원본 데이터 기준값은 backend/spokes/workspace/seoul/data/EDA.md 와 같습니다.
class TestCctvPreprocess:
    @classmethod
    def setup_class(cls):
        cls.summary = CctvService().read_summary()
        cls.by_district = {item.district: item for item in cls.summary.districts}

    def test_mapping_covers_31_stations_and_25_districts(self):
        assert len(POLICE_STATION_DISTRICTS) == 31
        assert set(POLICE_STATION_DISTRICTS.values()) == set(DISTRICTS)
        assert len(DISTRICTS) == 25

    def test_totals_match_source(self):
        assert self.summary.district_count == 25
        assert self.summary.cctv_total == 110628  # 2026.6월 누적
        assert self.summary.crime_total == 75878  # 2025년 발생
        assert self.summary.population_total == 9579177  # 2025년 자치구 합계

    def test_sources_have_no_missing_or_duplicates(self):
        rows = {item.source: item.used_row_count for item in self.summary.sources}
        assert rows == {"cctv": 25, "crime": 310, "population": 25}  # 범죄는 발생·검거 모두 사용
        for item in self.summary.sources:
            assert item.missing_count == 0 and item.duplicate_count == 0
            assert item.source_url.startswith("https://")

    def test_multi_station_districts_are_summed(self):
        gangnam = self.by_district["강남구"]
        assert gangnam.police_stations == ["강남", "수서"]
        assert gangnam.crime_count == (2 + 4 + 443 + 1023 + 1924) + (5 + 3 + 224 + 874 + 1231)
        assert self.by_district["중구"].police_stations == ["남대문", "중부"]

    def test_sexual_assault_labels_are_unified(self):
        # 성북서는 '강간', 종암서는 '강간,추행' 대신 '강간'으로 표기
        assert self.by_district["성북구"].sexual_assault_count == 67 + 53
        total = sum(item.sexual_assault_count for item in self.summary.districts)
        assert total == 5619

    def test_district_values(self):
        assert self.by_district["강남구"].cctv_count == 7364
        assert self.by_district["강남구"].population == 562508
        assert [item.district for item in self.summary.districts] == list(DISTRICTS)

    def test_arrest_counts_are_aggregated(self):
        assert sum(item.arrest_count for item in self.summary.districts) == 59721
        assert self.by_district["강남구"].arrest_count == (3 + 2 + 347 + 616 + 1729) + (3 + 2 + 200 + 586 + 1063)

    def test_english_snake_case_columns(self):
        frame, _ = PreprocessService().crime()
        assert all(column.isascii() and column == column.lower() for column in frame.columns)

    def test_merge_rejects_incomplete_tables(self):
        partial = pd.DataFrame({"district": ["강남구"], "cctv_count": [1]})
        full = pd.DataFrame({"district": list(DISTRICTS), "population": [1] * 25})
        with pytest.raises(ValueError):
            PreprocessService.merge(partial, full)
        with pytest.raises(ValueError):
            PreprocessService.merge()
