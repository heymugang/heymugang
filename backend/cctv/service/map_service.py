import copy
from typing import Any, TypedDict

import branca.colormap as cm
import folium

from ..handler.cctv_data_handler import CctvDataHandler
from ..model.allocation_request import StrategyName
from ..model.district_model import DISTRICTS

SEOUL_CENTER = (37.5636, 126.9869)
# 배분 대수가 많을수록 진한 보라색(헤이무강 브랜드 톤)
COLOR_STEPS = ["#f1ecfd", "#d4c4f6", "#ad8fea", "#8460d8", "#5b33b4", "#36137a"]
STRATEGY_LABELS: dict[StrategyName, str] = {
    "integer_programming": "정수계획법",
    "greedy": "Greedy",
    "weighted": "Weighted",
    "proportional": "Proportional",
    "equal": "Equal",
}
# 네이비 바탕, 범례 패널(브랜드 보라 테두리), 좁은 화면에서 450px 범례 축소
MAP_STYLE = """<style>
.leaflet-container{background:#0b1030}
.legend.leaflet-control{background:rgba(11,16,48,.86);border:1px solid #a78bfa;padding:2px 6px 4px}
@media (max-width:560px){.legend.leaflet-control{transform:scale(.6);transform-origin:top right}}
</style>"""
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

    def render(self, rows: list[DistrictMapRow], strategy: StrategyName, max_units: int) -> str:
        geojson = self.attach(CctvDataHandler().read_district_geojson(), rows)
        colormap = cm.LinearColormap(COLOR_STEPS, vmin=0, vmax=max(max_units, 1), text_color="#f5f3ff")
        colormap.caption = f"추가 배분 CCTV 대수 · {STRATEGY_LABELS[strategy]} (0 ~ 구별 최대 {max_units}대)"

        seoul = folium.Map(
            location=SEOUL_CENTER,
            zoom_start=11,
            min_zoom=10,
            tiles=None,
            control_scale=True,
            width="100%",
            height="100%",
        )
        # 배경 지도: API 키가 필요 없는 OpenStreetMap 타일을 네이비 바탕 위에 흐리게 깔아 야경 톤을 유지합니다.
        folium.TileLayer("OpenStreetMap", opacity=0.45, name="OpenStreetMap").add_to(seoul)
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
