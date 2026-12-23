from ...domain.constants.district_constants import DISTRICTS, POLICE_STATION_DISTRICTS
from ...adapter.outbound.external.google_map_singleton import GoogleMapSingleton


class GeocodingService:
    def __init__(self):
        self.gmaps = GoogleMapSingleton()

    def lookup(self, station: str):
        if station not in POLICE_STATION_DISTRICTS:
            raise ValueError("Unknown police station")

        results = self.gmaps.geocode(f"서울{station}경찰서")

        if not results:
            raise ValueError("Address not found")

        result = results[0]
        components = result.get("addressComponents", [])

        names = [item.get("longText") for item in components]

        district = next(
            (name for name in names if name in DISTRICTS),
            None
        )

        if "서울특별시" not in names or district is None:
            raise ValueError("Seoul district not found")

        location = result.get("location", {})
        expected = POLICE_STATION_DISTRICTS[station]

        return {
            "station": station,
            "address": result.get("formattedAddress"),
            "latitude": location.get("latitude"),
            "longitude": location.get("longitude"),
            "district": district,
            "expected_district": expected,
            "matches": district == expected,
        }
