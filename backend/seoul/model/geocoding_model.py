from pydantic import BaseModel, Field


class GeocodingRequest(BaseModel):
    station: str = Field(min_length=1, max_length=20)


class GeocodingResult(BaseModel):
    station: str
    address: str | None
    latitude: float | None
    longitude: float | None
    district: str
    expected_district: str
    matches: bool
    singleton_reused: bool
