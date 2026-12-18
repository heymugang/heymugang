from pydantic import BaseModel


class SeoulModel(BaseModel):
    district: str
    cctv_count: int
    murder_count: int
    robbery_count: int
    sexual_assault_count: int
    theft_count: int
    violence_count: int
    crime_count: int
    arrest_count: int
    police_stations: list[str]
    population: int
