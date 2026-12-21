import os
from pathlib import Path
from urllib.error import URLError

from dotenv import dotenv_values
from fastapi import APIRouter, HTTPException, Request, Response

from ..model.district_model import POLICE_STATION_DISTRICTS
from ..model.geocoding_model import GeocodingRequest, GeocodingResult
from ..service.geocoding_service import GeocodingService
from ..service.google_map_singleton import GoogleMapSingleton

router = APIRouter()


def demo_enabled(request: Request) -> bool:
    path = Path(__file__).resolve().parents[3] / ".env"  # backend/.env (spokes/seoul/controller 기준)
    enabled = dotenv_values(path).get("GEOCODING_DEMO_ENABLED") == "1"

    return (
        enabled
        and not os.getenv("VERCEL")
        and request.client is not None
        and request.client.host in {"127.0.0.1", "::1"}
    )


@router.get("/geocoding")
def stations(request: Request):
    return {
        "enabled": demo_enabled(request),
        "stations": list(POLICE_STATION_DISTRICTS),
    }


@router.post("/geocoding")
def geocode(data: GeocodingRequest, request: Request, response: Response):
    if not demo_enabled(request):
        raise HTTPException(403, "Local demo only")

    response.headers["Cache-Control"] = "no-store"

    try:
        result = GeocodingService().lookup(data.station)
        return GeocodingResult(
            **result,
            singleton_reused=GoogleMapSingleton() is GoogleMapSingleton(),
        )
    except ValueError:
        raise HTTPException(400, "Invalid station or geocoding result") from None
    except (URLError, TimeoutError):
        raise HTTPException(502, "Geocoding API unavailable") from None
