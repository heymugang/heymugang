import json
import re

import pytest

from backend.spokes.workspace.seoul.adapter.outbound.repository.cctv_data_handler import CctvDataHandler
from backend.spokes.workspace.seoul.use_cases.dtos.allocation_request import AllocationRequest
from backend.spokes.workspace.seoul.domain.constants.district_constants import DISTRICTS
from backend.spokes.workspace.seoul.use_cases.services.cctv_service import CctvService
from backend.spokes.workspace.seoul.use_cases.services.map_service import MapService


def allocated_counts(html: str) -> dict[str, int]:
    """지도 HTML 에 들어간 GeoJSON feature 속성에서 자치구별 배분 대수를 읽습니다."""
    counts: dict[str, int] = {}
    for raw in re.findall(r'"properties": (\{[^{}]*\})', html):
        props = json.loads(raw)
        if "allocated_count" in props:
            counts[props["district"]] = props["allocated_count"]
    return counts


# 08. 지도 시각화: 경계 25개 매핑, 단계구분도 렌더링, 알고리즘별 배분과의 연동
class TestMap:
    @classmethod
    def setup_class(cls):
        cls.service = CctvService()
        cls.default = cls.service.render_map(AllocationRequest())

    def test_geojson_has_25_districts(self):
        features = CctvDataHandler().read_district_geojson()["features"]
        assert sorted(feature["properties"]["name"] for feature in features) == sorted(DISTRICTS)

    def test_renders_folium_choropleth(self):
        html = self.default.html
        assert self.default.district_count == 25
        assert "leaflet" in html.lower() and "L.geoJson" in html
        # Folium 은 한글을 원문 또는 \uXXXX 이스케이프로 넣습니다.
        def contains(text: str) -> bool:
            return text in html or json.dumps(text)[1:-1] in html

        assert contains("추가 배분 CCTV 대수")  # 범례
        for alias in ("자치구", "인구수", "범죄 발생 건수", "기존 CCTV 대수", "치안 수요 점수", "추가 배분 CCTV"):
            assert contains(alias)  # 툴팁·팝업 항목
        assert len(allocated_counts(html)) == 25

    def test_basemap_follows_osm_tile_policy(self):
        html = self.default.html
        # sandbox(opaque origin)에서는 Referer 가 빠지므로 타일을 요청하지 않는 가드가 있어야 합니다.
        assert 'self.origin === "null"' in html
        guard, tile = html.index('self.origin === "null"'), html.index("L.tileLayer(")
        assert guard < tile
        assert html.count("L.tileLayer(") == 1  # folium 기본 타일 레이어(무조건 요청)는 만들지 않음
        assert '"https://tile.openstreetmap.org/{z}/{x}/{y}.png"' in html  # 정책이 지정한 정확한 URL
        assert "openstreetmap.org/copyright" in html  # 타일 사용 시 저작권 표기
        assert "tileerror" in html and "removeLayer" in html  # 타일 오류 시 단색 배경 fallback
        assert "background:#0b1030" in html

    def test_map_matches_selected_allocation(self):
        for strategy in ("integer_programming", "equal", "weighted"):
            request = AllocationRequest(strategy=strategy)
            mapped = allocated_counts(self.service.render_map(request).html)
            expected = {item.district: item.allocated_count for item in self.service.allocate(request).result.allocations}
            assert mapped == expected
            assert sum(mapped.values()) == 1000
            assert min(mapped.values()) >= 10 and max(mapped.values()) <= 150

    def test_map_changes_with_strategy(self):
        equal = allocated_counts(self.service.render_map(AllocationRequest(strategy="equal")).html)
        optimal = allocated_counts(self.default.html)
        assert set(equal.values()) == {40}
        assert optimal != equal and optimal["송파구"] == 150

    def test_attach_rejects_mismatched_districts(self):
        rows = [
            {"district": name, "population": 1, "crime_count": 1, "cctv_count": 1,
             "demand_score": 0.5, "demand_rank": 1, "allocated_count": 40}
            for name in DISTRICTS[:24]
        ]
        with pytest.raises(ValueError):
            MapService.attach(CctvDataHandler().read_district_geojson(), rows)
