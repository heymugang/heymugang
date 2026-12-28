import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

# Facade 공통 설정: 환경 변수 로드, 허용 Origin, 쿠키 이름, 한국 시간.
# backend/main.py 에 있던 값을 그대로 옮겼습니다(값·동작 변경 없음).
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"  # backend/.env
_env_mtime: float | None = None


def refresh_env(*, force: bool = False):
    """backend/.env 가 바뀌었으면 다시 읽습니다(서버 재시작 없이 키 교체 반영)."""
    global _env_mtime
    try:
        mtime = ENV_PATH.stat().st_mtime
    except OSError:
        return
    if force or _env_mtime != mtime:
        load_dotenv(ENV_PATH, override=True)
        _env_mtime = mtime


refresh_env(force=True)

# 통신 라이브러리는 요청 주소(인증키·조회 값 포함)를 INFO/DEBUG 로 그대로 기록합니다. 경고와 오류만 남깁니다.
for _name in ("httpx", "httpcore", "urllib3"):
    logging.getLogger(_name).setLevel(logging.WARNING)

FRONTEND_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://127.0.0.1:5173,http://localhost:5173,"
        "https://heymugang.com,https://www.heymugang.com",
    ).split(",")
    if origin.strip()
]
PUBLIC_BACKEND_URL = os.getenv("PUBLIC_BACKEND_URL", "").strip().rstrip("/")
ACCESS_COOKIE = "naebiseo_access"
VISIT_COOKIE = "naebiseo_visited"
KST = timezone(timedelta(hours=9))
# Swagger UI(/docs)에서 직접 호출을 허용하는 읽기 전용 GET 경로
SWAGGER_GET_PATHS = {"/titanic", "/titanic/learning", "/saju/lunar-calendar"}


def today_kst() -> str:
    return datetime.now(KST).date().isoformat()
