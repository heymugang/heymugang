import json
import os
from pathlib import Path
from threading import Lock
from urllib.parse import quote
from urllib.request import Request, urlopen

from dotenv import dotenv_values


class GoogleMapSingleton:
    _instance = None  # 객체를 저장할 변수
    _lock = Lock()    # 중복 객체 생성 방지

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
        return cls._instance

    def geocode(self, address: str):
        env_path = Path(__file__).resolve().parents[6] / ".env"  # backend/.env (spokes/workspace/seoul/adapter/outbound/external 기준)
        key = os.getenv("GOOGLE_MAPS_API_KEY") or dotenv_values(env_path).get("GOOGLE_MAPS_API_KEY")

        if not key:
            raise ValueError("Google Maps API key not found")

        encoded = quote(address, safe="")
        url = f"https://geocode.googleapis.com/v4/geocode/address/{encoded}?languageCode=ko&regionCode=kr"

        request = Request(url, headers={"X-Goog-Api-Key": key})

        with urlopen(request, timeout=15) as response:
            return json.load(response).get("results", [])
