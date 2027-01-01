"""만세력 엔진용 음력표·검증 데이터 생성 스크립트(개발 전용, 운영 API 에서 호출하지 않습니다).

1) KASI(한국천문연구원) '음양력 정보' 오픈 API(공공데이터포털 15012679, 이용허락범위 제한 없음)에서
   양력 1900-01-01 ~ 2050-12-31 의 일별 음력·일진을 받아 backend/persona/data/ 에 원본 CSV 로 저장합니다.
   (persona/data/ 는 .gitignore 대상입니다. 중단 후 다시 실행하면 받은 달은 건너뜁니다.)
2) 원본 CSV 에서 음력 달 목록(시작 양력일·음력 연/월·윤달·일수)을 만들어
   backend/persona/engine/data/kasi_lunar_months_1900_2050.json 에 저장합니다. 실행 중 엔진은 이 파일만 읽습니다.
3) 검증용으로 매월 1일의 KASI 일진을 backend/persona/fixtures/kasi_day_ganji_monthly.json 에 저장합니다.

실행(backend/ 에서): python scripts/saju_lunar_table_builder.py [--skip-download]
- 인증키는 backend/.env 의 KASI_API_KEY 를 씁니다. 요청 URL 에 키가 들어가므로 예외 원문·URL 은 출력하지 않습니다.
- TLS 는 httpx 기본 보안 설정을 그대로 씁니다.
"""

import argparse
import asyncio
import csv
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
RAW_CSV = BACKEND_DIR / "persona" / "data" / "kasi_lunar_daily_1900_2050.csv"
MONTHS_JSON = BACKEND_DIR / "persona" / "engine" / "data" / "kasi_lunar_months_1900_2050.json"
GANJI_FIXTURE = BACKEND_DIR / "persona" / "fixtures" / "kasi_day_ganji_monthly.json"

KASI_LUNAR_URL = "https://apis.data.go.kr/B090041/openapi/service/LrsrCldInfoService/getLunCalInfo"
START_YEAR = 1900
END_YEAR = 2050
CONCURRENCY = 1  # KASI 는 초당 요청 수를 제한합니다(429). 한 번에 하나씩 보냅니다.
REQUEST_INTERVAL_SECONDS = 0.4
MAX_RETRIES = 6
FIELDS = [
    "sol_date", "lun_year", "lun_month", "lun_day", "lun_leap", "lun_nday",
    "lun_secha", "lun_wolgeon", "lun_iljin", "sol_jd",
]
SOURCE = "한국천문연구원(KASI) 음양력 정보 오픈 API, 공공데이터포털 데이터 15012679 (이용허락범위 제한 없음)"


class SajuLunarTableBuilder:

    def __init__(self):
        load_dotenv(BACKEND_DIR / ".env")
        self.api_key = os.getenv("KASI_API_KEY", "")

    # ---------- 1) 원본 다운로드 ----------

    def _done_months(self) -> set[tuple[int, int]]:
        if not RAW_CSV.exists():
            return set()
        with open(RAW_CSV, encoding="utf-8") as f:
            return {(int(r["sol_date"][:4]), int(r["sol_date"][5:7])) for r in csv.DictReader(f)}

    async def _fetch_month(self, client: httpx.AsyncClient, year: int, month: int) -> list[dict]:
        params = {
            "serviceKey": self.api_key, "solYear": f"{year:04d}", "solMonth": f"{month:02d}",
            "numOfRows": 40, "_type": "json",
        }
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                result = await client.get(KASI_LUNAR_URL, params=params)
                payload = result.json()["response"]
                if payload["header"].get("resultCode") != "00":
                    raise ValueError("KASI result code")
                items = payload["body"]["items"]["item"]
                items = [items] if isinstance(items, dict) else items
                return [self._to_row(item) for item in items]
            except Exception as error:  # 원문에 인증키가 섞일 수 있어 종류만 남깁니다.
                if attempt == MAX_RETRIES:
                    raise RuntimeError(f"{year}-{month:02d} 실패 ({type(error).__name__})") from None
                await asyncio.sleep(min(60, 5 * 2 ** (attempt - 1)))
        return []

    @staticmethod
    def _to_row(item: dict) -> dict:
        return {
            "sol_date": f"{int(item['solYear']):04d}-{int(item['solMonth']):02d}-{int(item['solDay']):02d}",
            "lun_year": int(item["lunYear"]),
            "lun_month": int(item["lunMonth"]),
            "lun_day": int(item["lunDay"]),
            "lun_leap": 1 if item.get("lunLeapmonth") == "윤" else 0,
            "lun_nday": int(item["lunNday"]),
            "lun_secha": item.get("lunSecha") or "",
            "lun_wolgeon": item.get("lunWolgeon") or "",
            "lun_iljin": item.get("lunIljin") or "",
            "sol_jd": int(item["solJd"]),
        }

    async def download(self) -> None:
        if not self.api_key:
            sys.exit("backend/.env 에 KASI_API_KEY 가 없습니다.")
        done = self._done_months()
        todo = [(y, m) for y in range(START_YEAR, END_YEAR + 1) for m in range(1, 13) if (y, m) not in done]
        print(f"받을 달: {len(todo)} (이미 받은 달: {len(done)})")
        RAW_CSV.parent.mkdir(parents=True, exist_ok=True)
        write_header = not RAW_CSV.exists() or RAW_CSV.stat().st_size == 0
        semaphore = asyncio.Semaphore(CONCURRENCY)
        async with httpx.AsyncClient(timeout=20) as client:

            async def one(year: int, month: int) -> list[dict]:
                async with semaphore:
                    rows = await self._fetch_month(client, year, month)
                    await asyncio.sleep(REQUEST_INTERVAL_SECONDS)
                    return rows

            for start in range(0, len(todo), 48):  # 4년 단위로 받아 바로 기록(중단 대비)
                chunk = todo[start:start + 48]
                results = await asyncio.gather(*(one(y, m) for y, m in chunk))
                with open(RAW_CSV, "a", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=FIELDS)
                    if write_header:
                        writer.writeheader()
                        write_header = False
                    for rows in results:
                        writer.writerows(rows)
                print(f"  {chunk[0][0]}-{chunk[0][1]:02d} ~ {chunk[-1][0]}-{chunk[-1][1]:02d} 저장")

    # ---------- 2) 음력 달 목록 · 3) 일진 검증 데이터 ----------

    @staticmethod
    def _load_rows() -> list[dict]:
        with open(RAW_CSV, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        rows.sort(key=lambda r: r["sol_date"])
        return rows

    def build(self) -> None:
        rows = self._load_rows()
        self._check_continuity(rows)
        months: list[list] = []
        for row in rows:
            key = (int(row["lun_year"]), int(row["lun_month"]), int(row["lun_leap"]))
            if months and tuple(months[-1][1:4]) == key:
                continue
            sol = date.fromisoformat(row["sol_date"])
            start = sol - timedelta(days=int(row["lun_day"]) - 1)  # 첫 달은 1일 이전부터 시작할 수 있습니다.
            months.append([start.isoformat(), key[0], key[1], key[2], int(row["lun_nday"])])
        for prev, nxt in zip(months, months[1:]):
            gap = (date.fromisoformat(nxt[0]) - date.fromisoformat(prev[0])).days
            if gap != prev[4]:
                raise SystemExit(f"음력 달 길이 불일치: {prev} → {nxt}")
        MONTHS_JSON.parent.mkdir(parents=True, exist_ok=True)
        MONTHS_JSON.write_text(
            json.dumps(
                {
                    "source": SOURCE,
                    "supported_solar_range": [rows[0]["sol_date"], rows[-1]["sol_date"]],
                    "columns": ["solar_start", "lunar_year", "lunar_month", "is_leap_month", "days"],
                    "months": months,
                },
                ensure_ascii=False, separators=(",", ":"),
            )
            + "\n",
            encoding="utf-8",
        )
        ganji = {r["sol_date"]: r["lun_iljin"][:2] for r in rows if r["sol_date"].endswith("-01")}
        GANJI_FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        GANJI_FIXTURE.write_text(
            json.dumps({"source": SOURCE, "day_ganji": ganji}, ensure_ascii=False, indent=0) + "\n",
            encoding="utf-8",
        )
        print(f"음력 달 {len(months)}개 → {MONTHS_JSON.relative_to(BACKEND_DIR)}")
        print(f"일진 검증 {len(ganji)}건 → {GANJI_FIXTURE.relative_to(BACKEND_DIR)}")

    @staticmethod
    def _check_continuity(rows: list[dict]) -> None:
        expected = date(START_YEAR, 1, 1)
        for row in rows:
            if date.fromisoformat(row["sol_date"]) != expected:
                raise SystemExit(f"양력 날짜 누락·중복: {expected} 기대, {row['sol_date']} 발견")
            expected += timedelta(days=1)
        if expected != date(END_YEAR + 1, 1, 1):
            raise SystemExit(f"데이터가 {expected} 에서 끝났습니다.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-download", action="store_true", help="이미 받은 원본 CSV 로 표만 다시 만듭니다.")
    args = parser.parse_args()
    builder = SajuLunarTableBuilder()
    if not args.skip_download:
        asyncio.run(builder.download())
    builder.build()


if __name__ == "__main__":
    main()
