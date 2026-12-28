import csv
import os
import ssl
import time
from pathlib import Path

import requests
from dotenv import find_dotenv, load_dotenv
from requests.adapters import HTTPAdapter

load_dotenv(find_dotenv())


class LegacyTLSAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        ctx = ssl.create_default_context()
        ctx.set_ciphers("DEFAULT@SECLEVEL=1")
        kwargs["ssl_context"] = ctx
        return super().init_poolmanager(*args, **kwargs)


class DataDownloadService:
    def __init__(self):
        self.decoding_key = os.getenv("KASI_API_KEY")
        if not self.decoding_key:
            raise ValueError(".env 파일에서 KASI_API_KEY를 찾을 수 없습니다.")
        self.url = "https://apis.data.go.kr/B090041/openapi/service/LrsrCldInfoService/getLunCalInfo"

        self.data_dir = Path(__file__).resolve().parent.parent / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def _fetch_month_with_retry(
        self, session: requests.Session, year: int, month: int, max_retries: int = 5
    ) -> list[dict]:
        params = {
            "ServiceKey": self.decoding_key,
            "solYear": str(year),
            "solMonth": f"{month:02d}",
            "numOfRows": 50,
            "_type": "json",
        }
        for attempt in range(1, max_retries + 1):
            try:
                res = session.get(self.url, params=params, timeout=15)
                data = res.json()
                items = data["response"]["body"]["items"]["item"]
                return [items] if isinstance(items, dict) else items
            except Exception as e:
                if attempt == max_retries:
                    # 예외 원문의 요청 URL 에 인증키가 있으므로 종류만 남깁니다.
                    raise RuntimeError(
                        f"[{year}-{month:02d}] {max_retries}회 재시도 실패 ({type(e).__name__})"
                    ) from None
                wait = attempt * 2
                print(f"[{year}-{month:02d}] 일시적 지연, {wait}초 후 재시도 ({attempt}/{max_retries})...")
                time.sleep(wait)
        return []

    def download_lunar_calendar(
        self,
        start_year: int = 1970,
        end_year: int = 2020,
        filename: str = "lunar_calendar_1970_2020.csv",
    ) -> Path:
        file_path = self.data_dir / filename

        # 이미 저장 완료된 연도 확인 (중단 후 재실행 시 이어받기)
        completed_years: set[int] = set()
        if file_path.exists() and file_path.stat().st_size > 0:
            with open(file_path, "r", encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    if row.get("solYear"):
                        completed_years.add(int(row["solYear"]))

        session = requests.Session()
        session.mount("https://", LegacyTLSAdapter())

        for year in range(start_year, end_year + 1):
            if year in completed_years:
                print(f"{year}년 이미 저장됨 (건너뜀)")
                continue

            year_rows: list[dict] = []
            for month in range(1, 13):
                items = self._fetch_month_with_retry(session, year, month)
                year_rows.extend(items)
                time.sleep(0.15)

            if not year_rows:
                print(f"{year}년 데이터 없음 (건너뜀)")
                continue

            # 1년 치가 완료될 때마다 즉시 파일에 기록
            write_header = not file_path.exists() or file_path.stat().st_size == 0
            with open(file_path, "a", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=list(year_rows[0].keys()))
                if write_header:
                    writer.writeheader()
                writer.writerows(year_rows)

            print(f"{year}년 저장 완료 ({len(year_rows)}일)")

        print(f"전체 완료: {file_path}")
        return file_path


if __name__ == "__main__":
    service = DataDownloadService()
    service.download_lunar_calendar()
