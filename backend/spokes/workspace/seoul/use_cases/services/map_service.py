import copy
from typing import Any, TypedDict

import branca.colormap as cm
import folium
from branca.element import MacroElement
from jinja2 import Template

from ...adapter.outbound.repository.cctv_data_handler import CctvDataHandler
from ...domain.constants.allocation_constants import StrategyName
from ...domain.constants.district_constants import DISTRICTS

SEOUL_CENTER = (37.5636, 126.9869)
# 배분 대수가 많을수록 진한 보라색(헤이무강 브랜드 톤)
COLOR_STEPS = ["#f1ecfd", "#d4c4f6", "#ad8fea", "#8460d8", "#5b33b4", "#36137a"]
STRATEGY_LABELS: dict[StrategyName, str] = {
    "integer_programming": "정수계획법",
    "greedy": "탐욕 알고리즘",
    "weighted": "가중치 배분",
    "proportional": "비례 배분",
    "equal": "균등 배분",
    "genetic": "유전 알고리즘",
}
# 네이비 바탕, 범례 패널(브랜드 보라 테두리), 좁은 화면에서 450px 범례 축소
# leaflet.css 가 이 스타일보다 뒤에 로드되므로 .leaflet-container 보다 구체적인 선택자로 배경색을 지정합니다.
MAP_STYLE = """<style>
html,body{background:#0b1030}
div.folium-map.leaflet-container{background:#0b1030}
.legend.leaflet-control{background:rgba(11,16,48,.86);border:1px solid #a78bfa;padding:2px 6px 4px}
@media (max-width:560px){.legend.leaflet-control{transform:scale(.6);transform-origin:top right}}
</style>"""
OSM_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"  # 타일 정책이 지정한 정확한 URL
OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
BOUNDARY_ATTRIBUTION = "경계: KOSTAT 2013 · southkorea/seoul-maps"
TILE_ERROR_LIMIT = 3  # 타일 오류가 이만큼 나면 배경 타일을 걷어 내고 단색 배경 + 경계만 표시


class SafeBasemap(MacroElement):
    """OpenStreetMap 배경 타일을 '보낼 수 있을 때만' 추가하고, 실패하면 단색 배경으로 되돌립니다.

    OSM Tile Usage Policy 는 브라우저가 유효한 Referer 를 보내야 하며, Referer 를 지운 트래픽은 예고 없이 차단합니다.
    이 지도는 프론트엔드에서 sandbox="allow-scripts" iframe(srcdoc, opaque origin)으로 격리되는데,
    Chromium 계열 브라우저는 opaque origin 문서의 요청에 Referer 를 보내지 않아 'Access blocked' 타일을 받습니다.
    그래서 opaque origin(self.origin === "null")에서는 타일을 아예 요청하지 않고(정책 위반 요청 0건),
    실제 출처에서 열린 경우에만 타일을 붙이며, 오류가 반복되면 타일 레이어를 제거합니다.
    """

    _template = Template("""
{% macro script(this, kwargs) %}
(function () {
    var map = {{ this._parent.get_name() }};
    map.attributionControl.addAttribution({{ this.boundary|tojson }});
    if (self.origin === "null") { return; }
    var errors = 0;
    var tiles = L.tileLayer({{ this.url|tojson }}, {
        maxZoom: 19, opacity: 0.45, attribution: {{ this.attribution|tojson }},
        referrerPolicy: "strict-origin-when-cross-origin"
    });
    tiles.on("tileerror", function () {
        errors += 1;
        if (errors >= {{ this.limit }} && map.hasLayer(tiles)) { map.removeLayer(tiles); }
    });
    tiles.addTo(map);
})();
{% endmacro %}
""")

    def __init__(self):
        super().__init__()
        self._name = "SafeBasemap"
        self.url = OSM_TILE_URL
        self.attribution = OSM_ATTRIBUTION
        self.boundary = BOUNDARY_ATTRIBUTION
        self.limit = TILE_ERROR_LIMIT


TOOLTIP_FIELDS = [
    ("district", "자치구"),
    ("population_text", "인구수"),
    ("crime_text", "범죄 발생 건수"),
    ("cctv_text", "기존 CCTV 대수"),
    ("demand_text", "치안 수요 점수"),
    ("allocated_text", "추가 배분 CCTV"),
]


class DistrictMapRow(TypedDict):
    district: str
    population: int
    crime_count: int
    cctv_count: int
    demand_score: float
    demand_rank: int
    allocated_count: int


class MapService:
    """Use case: 자치구 경계 GeoJSON 에 배분 결과를 붙여 Folium 단계구분도(Choropleth) HTML 을 만듭니다."""

    def __init__(self):
        pass

    def render(self, rows: list[DistrictMapRow], strategy: StrategyName, max_units: int, plan_year: int) -> str:
        geojson = self.attach(CctvDataHandler().read_district_geojson(), rows)
        colormap = cm.LinearColormap(COLOR_STEPS, vmin=0, vmax=max(max_units, 1), text_color="#f5f3ff")
        colormap.caption = (
            f"{plan_year}년 배분 계획 · 추가 배분 CCTV 대수 · {STRATEGY_LABELS[strategy]} (0 ~ 구별 최대 {max_units}대)"
        )

        seoul = folium.Map(
            location=SEOUL_CENTER,
            zoom_start=11,
            min_zoom=10,
            tiles=None,
            control_scale=True,
            width="100%",
            height="100%",
        )
        # 기본 배경은 네이비 단색입니다. OSM 타일은 Referer 를 보낼 수 있는 실제 출처에서만 붙습니다(SafeBasemap).
        SafeBasemap().add_to(seoul)
        seoul.get_root().header.add_child(folium.Element(MAP_STYLE))
        layer = folium.GeoJson(
            geojson,
            name="자치구별 CCTV 추가 배분",
            style_function=lambda feature: {
                "fillColor": colormap(feature["properties"]["allocated_count"]),
                "color": "#ede9fe",
                "weight": 1,
                "fillOpacity": 0.8,
            },
            highlight_function=lambda feature: {"color": "#fde68a", "weight": 3, "fillOpacity": 0.92},
            tooltip=folium.GeoJsonTooltip(
                fields=[field for field, _ in TOOLTIP_FIELDS],
                aliases=[alias for _, alias in TOOLTIP_FIELDS],
                sticky=True,
            ),
            popup=folium.GeoJsonPopup(
                fields=[field for field, _ in TOOLTIP_FIELDS],
                aliases=[alias for _, alias in TOOLTIP_FIELDS],
            ),
        ).add_to(seoul)
        for feature in geojson["features"]:  # 모바일에서도 보이도록 구 이름·배분 대수 라벨
            lat, lon = self.centroid(feature)
            props = feature["properties"]
            folium.Marker(
                (lat, lon),
                icon=folium.DivIcon(
                    icon_size=(64, 26),
                    icon_anchor=(32, 13),
                    html=(
                        '<div style="font:600 10px/1.15 system-ui,sans-serif;color:#fff;text-align:center;'
                        'text-shadow:0 0 3px #000,0 0 2px #000;pointer-events:none">'
                        f'{props["district"]}<br>+{props["allocated_count"]}</div>'
                    ),
                ),
                interactive=False,
            ).add_to(seoul)
        colormap.add_to(seoul)
        seoul.fit_bounds(layer.get_bounds())
        return seoul.get_root().render()

    @staticmethod
    def attach(geojson: dict[str, Any], rows: list[DistrictMapRow]) -> dict[str, Any]:
        """경계 feature 에 자치구별 값(툴팁 표시 문자열 포함)을 붙입니다. 25개 구가 1:1 로 맞지 않으면 실패합니다."""
        by_district = {row["district"]: row for row in rows}
        features = geojson.get("features", [])
        names = [feature.get("properties", {}).get("name") for feature in features]
        if sorted(names) != sorted(DISTRICTS) or sorted(by_district) != sorted(DISTRICTS):
            raise ValueError("map: 경계 데이터와 배분 결과의 자치구 25개가 1:1 로 맞지 않습니다.")

        result = copy.deepcopy(geojson)
        for feature in result["features"]:
            row = by_district[feature["properties"]["name"]]
            feature["properties"].update({
                "district": row["district"],
                "allocated_count": row["allocated_count"],
                "population_text": f"{row['population']:,}명",
                "crime_text": f"{row['crime_count']:,}건",
                "cctv_text": f"{row['cctv_count']:,}대",
                "demand_text": f"{row['demand_score']:.3f} ({row['demand_rank']}위)",
                "allocated_text": f"+{row['allocated_count']}대 → {row['cctv_count'] + row['allocated_count']:,}대",
            })
        return result

    @staticmethod
    def centroid(feature: dict[str, Any]) -> tuple[float, float]:
        """폴리곤 외곽선 꼭짓점 평균(라벨 위치용 근사값)을 (위도, 경도)로 돌려줍니다."""
        ring = feature["geometry"]["coordinates"][0]
        if feature["geometry"]["type"] == "MultiPolygon":
            ring = ring[0]
        lon = sum(point[0] for point in ring) / len(ring)
        lat = sum(point[1] for point in ring) / len(ring)
        return lat, lon
