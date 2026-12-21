import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from seoul.controller.cctv_controller import router as cctv_router
from contact.controller.contact_controller import router as contact_router
from contact.controller.mailbox_controller import router as mailbox_router
from launcher.feature.controller.feature_controller import router as feature_router
from persona.controller.saju_admin_controller import router as saju_admin_router
from persona.controller.saju_controller import router as saju_router
from titanic.controller.titanic_controller import router as titanic_router

ENV_PATH = Path(__file__).with_name(".env")
_env_mtime: float | None = None


def refresh_env(*, force: bool = False):
    global _env_mtime
    try:
        mtime = ENV_PATH.stat().st_mtime
    except OSError:
        return
    if force or _env_mtime != mtime:
        load_dotenv(ENV_PATH, override=True)
        _env_mtime = mtime


refresh_env(force=True)

app = FastAPI()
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
COOKIE = "naebiseo_access"
VISIT_COOKIE = "naebiseo_visited"
KST = timezone(timedelta(hours=9))
# Swagger UI(/docs)에서 직접 호출을 허용하는 읽기 전용 GET 경로
SWAGGER_GET_PATHS = {"/titanic", "/titanic/learning", "/saju/lunar-calendar"}
app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

CAPITALS = {
    "한국": "서울",
    "대한민국": "서울",
    "미국": "워싱턴 D.C.",
    "일본": "도쿄",
    "중국": "베이징",
}

PLANETS = {
    "수성": "1번째",
    "금성": "2번째",
    "지구": "3번째",
    "화성": "4번째",
    "목성": "5번째",
    "토성": "6번째",
    "천왕성": "7번째",
    "해왕성": "8번째",
}

CURRENCIES = {
    "한국": "원",
    "미국": "달러",
    "일본": "엔",
    "중국": "위안",
    "영국": "파운드",
}

# 수도와 화폐 질문에 공통으로 쓰는 질문 끝맺음
QUESTION_END = (
    r"(?:\s*[는은가])?\s*"
    r"(?:어딘가|어디(?:야|예요|인가|인가요|입니까|인지\s*알려\s*줘)?|"
    r"뭔가|뭐(?:야|예요|죠|인가요)?|무엇(?:인가|인가요|입니까)?|알려\s*줘)?"
    r"\s*[?!.]*"
)

CAPITAL_QUESTION = re.compile(
    r"(대한민국|한국|미국|일본|중국)(?:\s*의)?\s*수도" + QUESTION_END
)

PLANET_QUESTION = re.compile(
    r"(수성|금성|지구|화성|목성|토성|천왕성|해왕성)(?:\s*[는은])?\s*"
    r"(?:몇\s*번째(?:\s*행성)?(?:\s*(?:야|예요|인가|인가요|입니까))?|"
    r"어디(?:야|예요|인가요|입니까|인지\s*알려\s*줘)?|"
    r"뭐(?:야|예요|죠)?|알려\s*줘)?\s*[?!.]*"
)

CURRENCY_QUESTION = re.compile(
    r"(대한민국|한국|미국|일본|중국|영국)(?:\s*의)?\s*(?:화폐\s*단위|화폐|통화)"
    + QUESTION_END
)


class Credentials(BaseModel):
    email: str
    password: str


class Question(BaseModel):
    question: str


def require_frontend(request: Request):
    if (
        request.method == "GET"
        and request.url.path in SWAGGER_GET_PATHS
        and request.headers.get("sec-fetch-site") == "same-origin"
    ):
        # Behind a proxy, use the configured public URL for the exact Referer check.
        docs_path = app.url_path_for("swagger_ui_html")
        docs_url = (
            f"{PUBLIC_BACKEND_URL}{docs_path}"
            if PUBLIC_BACKEND_URL
            else str(request.url_for("swagger_ui_html"))
        )
        if request.headers.get("referer") == docs_url:
            return
    if request.headers.get("origin") not in FRONTEND_ORIGINS:
        raise HTTPException(403, "허용되지 않은 요청입니다.")


app.include_router(titanic_router, dependencies=[Depends(require_frontend)])
app.include_router(saju_router, dependencies=[Depends(require_frontend)])
app.include_router(cctv_router, dependencies=[Depends(require_frontend)])
# 이메일 문의는 비로그인 방문자도 쓰므로 Origin 검사만 하고, 반복 발송은 Service 에서 막습니다.
app.include_router(contact_router, dependencies=[Depends(require_frontend)])


async def auth_request(method: str, path: str, *, token=None, body=None):
    refresh_env()
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
    if not url or not key:
        raise HTTPException(503, "백엔드의 Supabase 환경 변수를 확인하세요.")

    headers = {"apikey": key}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            result = await client.request(
                method, f"{url.rstrip('/')}/auth/v1/{path}",
                headers=headers, json=body,
            )
    except httpx.RequestError as error:
        raise HTTPException(502, "인증 서버에 연결할 수 없습니다.") from error
    if result.status_code == 429:
        raise HTTPException(429, "잠시 후 다시 시도해 주세요.")
    if result.status_code >= 500:
        raise HTTPException(502, "인증 서버 오류입니다.")
    return result


async def current_user(naebiseo_access: str | None = Cookie(default=None)):
    if not naebiseo_access:
        raise HTTPException(401, "로그인해 주세요.")
    result = await auth_request("GET", "user", token=naebiseo_access)
    if not result.is_success:
        raise HTTPException(401, "다시 로그인해 주세요.")
    return result.json()


# 피처작업(파일 업로드)은 로그인한 사용자만 사용할 수 있습니다.
app.include_router(
    feature_router, dependencies=[Depends(require_frontend), Depends(current_user)]
)


def get_admin_emails() -> set[str]:
    refresh_env()
    raw = os.getenv("ADMIN_EMAILS", "")
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


def is_admin_user(user: dict) -> bool:
    app_meta = user.get("app_metadata") or {}
    if app_meta.get("role") == "admin":
        return True
    email = (user.get("email") or "").strip().lower()
    return bool(email and email in get_admin_emails())


async def require_admin(user=Depends(current_user)):
    if not is_admin_user(user):
        raise HTTPException(403, "관리자 권한이 필요합니다.")
    return user


# CEO 만수 우편함: 관리자만 문의 목록·본문·첨부파일에 접근할 수 있습니다.
app.include_router(
    mailbox_router, dependencies=[Depends(require_frontend), Depends(require_admin)]
)
# 만수도령 사주 요청 관리: 관리자만 요청 현황 조회·처리 상태 변경을 할 수 있습니다.
app.include_router(
    saju_admin_router, dependencies=[Depends(require_frontend), Depends(require_admin)]
)


def today_kst() -> str:
    return datetime.now(KST).date().isoformat()


async def supabase_admin_request(
    method: str, path: str, *, json_body=None, params=None
):
    refresh_env()
    url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not service_key:
        raise HTTPException(
            503, "백엔드의 SUPABASE_SERVICE_ROLE_KEY 환경 변수를 확인하세요."
        )

    headers = {"apikey": service_key}
    if not service_key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {service_key}"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            return await client.request(
                method,
                f"{url.rstrip('/')}/{path.lstrip('/')}",
                headers=headers,
                json=json_body,
                params=params,
            )
    except httpx.RequestError as error:
        raise HTTPException(502, "Supabase 서버에 연결할 수 없습니다.") from error


def set_session_cookie(response: Response, session: dict):
    response.set_cookie(
        COOKIE, session["access_token"], httponly=True, samesite="lax",
        max_age=session.get("expires_in", 3600),
    )


@app.post("/login", dependencies=[Depends(require_frontend)], include_in_schema=False)
async def login(data: Credentials, response: Response):
    # 프론트에서 넘어온 이메일과 진입시간을 작성하는 로그
    print(f"[login] email={data.email}, time={datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", flush=True)

    result = await auth_request(
        "POST", "token?grant_type=password", body=data.model_dump()
    )
    if not result.is_success:
        raise HTTPException(401, "이메일 또는 비밀번호를 확인하세요.")
    session = result.json()
    set_session_cookie(response, session)
    user = session["user"]
    return {"email": user["email"], "is_admin": is_admin_user(user)}


@app.post("/signup", dependencies=[Depends(require_frontend)], include_in_schema=False)
async def signup(data: Credentials, response: Response):
    result = await auth_request("POST", "signup", body=data.model_dump())
    payload = result.json()
    if not result.is_success:
        detail = (
            payload.get("msg")
            or payload.get("error_description")
            or payload.get("message")
            or "회원가입에 실패했습니다."
        )
        raise HTTPException(result.status_code, detail)
    if payload.get("access_token"):
        set_session_cookie(response, payload)
        user = payload.get("user") or {}
        return {
            "email": user.get("email", data.email),
            "confirmed": True,
            "is_admin": is_admin_user(user),
        }
    return {"email": data.email, "confirmed": False, "is_admin": False}


@app.get("/me", include_in_schema=False)
async def me(user=Depends(current_user)):
    return {"email": user["email"], "is_admin": is_admin_user(user)}


@app.post("/visit", dependencies=[Depends(require_frontend)], include_in_schema=False)
async def record_visit(
    response: Response, naebiseo_visited: str | None = Cookie(default=None)
):
    refresh_env()
    today = today_kst()
    if naebiseo_visited == today:
        return {"ok": True, "counted": False}

    if not os.getenv("SUPABASE_URL") or not os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
        return {"ok": True, "counted": False}

    try:
        result = await supabase_admin_request(
            "POST",
            "rest/v1/rpc/increment_daily_visit",
            json_body={"target_date": today},
        )
    except HTTPException:
        return {"ok": True, "counted": False}

    if not result.is_success:
        return {"ok": True, "counted": False}

    response.set_cookie(
        VISIT_COOKIE, today, httponly=True, samesite="lax", max_age=86400
    )
    return {"ok": True, "counted": True}


@app.get("/admin/stats", dependencies=[Depends(require_frontend)], include_in_schema=False)
async def admin_stats(user=Depends(require_admin)):
    today = today_kst()
    visit_res = await supabase_admin_request(
        "GET",
        "rest/v1/daily_visits",
        params={"visit_date": f"eq.{today}", "select": "visit_count"},
    )
    if not visit_res.is_success:
        visit_err = {}
        try:
            visit_err = visit_res.json()
        except ValueError:
            visit_err = {}
        if visit_res.status_code in (401, 403) or visit_err.get("code") == "42501":
            raise HTTPException(
                502,
                "daily_visits 테이블의 service_role 조회 권한이 없습니다. "
                "Supabase SQL Editor에서 'GRANT SELECT, INSERT, UPDATE ON TABLE public.daily_visits TO service_role;'을 실행해 주세요.",
            )
        raise HTTPException(
            502,
            "오늘 방문자 수 조회에 실패했습니다. Supabase daily_visits 테이블을 확인하세요.",
        )
    visit_rows = visit_res.json()
    today_visitors = visit_rows[0]["visit_count"] if visit_rows else 0

    users_res = await supabase_admin_request(
        "GET",
        "auth/v1/admin/users",
        params={"page": 1, "per_page": 1},
    )
    if not users_res.is_success:
        raise HTTPException(502, "전체 회원 수 조회에 실패했습니다.")
    users_payload = users_res.json()
    total_members = users_payload.get("total")
    if total_members is None:
        header_total = users_res.headers.get("x-total-count")
        total_members = (
            int(header_total)
            if header_total and header_total.isdigit()
            else len(users_payload.get("users") or [])
        )

    return {
        "email": user["email"],
        "today_visitors": int(today_visitors),
        "total_members": int(total_members),
    }


@app.post("/logout", dependencies=[Depends(require_frontend)], include_in_schema=False)
async def logout(response: Response, naebiseo_access: str | None = Cookie(default=None)):
    if naebiseo_access:
        result = await auth_request("POST", "logout?scope=local", token=naebiseo_access)
        if not result.is_success and result.status_code not in (401, 403):
            raise HTTPException(502, "로그아웃에 실패했습니다. 다시 시도하세요.")
    response.delete_cookie(COOKIE, httponly=True, samesite="lax")
    return {"ok": True}


@app.post("/chat", dependencies=[Depends(require_frontend), Depends(current_user)], include_in_schema=False)
def chat(data: Question):
    question = data.question.strip()

    match = CAPITAL_QUESTION.fullmatch(question)
    if match:
        country = match.group(1)
        return {"answer": f"{CAPITALS[country]}입니다."}

    match = PLANET_QUESTION.fullmatch(question)
    if match:
        planet = match.group(1)
        return {"answer": f"태양에서 {PLANETS[planet]} 행성입니다."}

    match = CURRENCY_QUESTION.fullmatch(question)
    if match:
        country = match.group(1)
        if country == "대한민국":
            country = "한국"
        return {"answer": f"{CURRENCIES[country]}입니다."}

    return {"answer": "해당 정보가 없습니다."}
