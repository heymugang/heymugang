import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from admin.controller.admin_controller import router as admin_router
from admin.service.admin_activity_service import AdminActivityService
from auth.controller.auth_controller import router as auth_router
from auth.service.auth_service import GUEST_COOKIE, VISITOR_COOKIE, VISITOR_COOKIE_SECONDS, AuthService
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

# 접속 및 활동 이력 기록(허용된 프론트엔드 요청만).
# - 익명 방문자 식별자 쿠키(naebiseo_vid)가 없으면 발급합니다. 회원·게스트로 바뀌어도 같은 값이라 방문자 수가 한 번만 집계됩니다.
# - 경로·응답 코드만 보고 요청 본문(채팅 내용, 사주 입력, 비밀번호)은 읽지 않으며, IP·User-Agent 도 기록하지 않습니다.
@app.middleware("http")
async def record_activity(request: Request, call_next):
    if request.method == "OPTIONS" or request.headers.get("origin") not in FRONTEND_ORIGINS:
        return await call_next(request)

    auth_service = AuthService()
    visitor_id = request.cookies.get(VISITOR_COOKIE)
    issue_visitor_cookie = not auth_service.is_valid_visitor_id(visitor_id)
    if issue_visitor_cookie:
        visitor_id = auth_service.new_visitor_id()

    response = await call_next(request)

    try:
        activity_service = AdminActivityService()
        events = activity_service.events_for(
            request.method,
            request.url.path,
            response.status_code,
            getattr(request.state, "activity_page_path", None),
        )
        if events:
            identity = await auth_service.resolve_actor(
                visitor_id=visitor_id,
                access_token=request.cookies.get(COOKIE),
                guest_cookie=request.cookies.get(GUEST_COOKIE),
                member_user_id=getattr(request.state, "activity_member_id", None),
                guest_token=getattr(request.state, "activity_guest_token", None),
            )
            if identity:
                await activity_service.record(
                    visitor_key=identity.visitor_key,
                    actor_type=identity.actor_type,
                    actor_key=identity.actor_key,
                    events=events,
                )
    except Exception as error:  # 활동 기록 실패가 원래 응답을 막지 않게 합니다.
        print(f"[activity] record skipped: {type(error).__name__}", flush=True)

    if issue_visitor_cookie:
        response.set_cookie(
            VISITOR_COOKIE, visitor_id, httponly=True, samesite="lax", max_age=VISITOR_COOKIE_SECONDS
        )
    return response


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


# POST /visit 요청 스키마(선택): 지금 보고 있는 화면 경로. 경로는 서비스 이름으로만 바꿔 기록하고 저장하지 않습니다.
class VisitRequest(BaseModel):
    path: str | None = Field(default=None, max_length=200)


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
# 게스트로 시작하기: 로그인 없이 쓰는 기능이므로 Origin 검사만 합니다.
app.include_router(auth_router, dependencies=[Depends(require_frontend)])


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


async def require_admin(request: Request, user=Depends(current_user)):
    if not is_admin_user(user):
        raise HTTPException(403, "관리자 권한이 필요합니다.")
    # 관리자 라우터(backend/admin)가 응답의 email 필드에 쓰도록 넘깁니다.
    request.state.admin_email = user.get("email") or ""
    return user


# 채팅: 회원 또는 게스트(서명·유효 시간 검증)만 사용할 수 있습니다. 관리자 API 는 계속 require_admin 으로만 엽니다.
async def current_member_or_guest(
    request: Request, naebiseo_access: str | None = Cookie(default=None)
):
    if naebiseo_access:
        result = await auth_request("GET", "user", token=naebiseo_access)
        if result.is_success:
            return {"role": "member", "user": result.json()}
    if AuthService().verify_guest_token(request.cookies.get(GUEST_COOKIE)):
        return {"role": "guest"}
    raise HTTPException(401, "로그인하거나 게스트로 시작해 주세요.")


# 관리자 대시보드 통계·접속 및 활동 이력: 관리자만 조회할 수 있습니다(게스트·일반 회원은 401/403).
app.include_router(
    admin_router, dependencies=[Depends(require_frontend), Depends(require_admin)]
)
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
async def login(data: Credentials, request: Request, response: Response):
    result = await auth_request(
        "POST", "token?grant_type=password", body=data.model_dump()
    )
    if not result.is_success:
        raise HTTPException(401, "이메일 또는 비밀번호를 확인하세요.")
    session = result.json()
    set_session_cookie(response, session)
    # 게스트로 쓰다가 로그인하면 게스트 세션을 끝냅니다(방문자 식별자는 유지되어 방문자 수는 한 번만 집계).
    response.delete_cookie(GUEST_COOKIE, httponly=True, samesite="lax")
    user = session["user"]
    request.state.activity_member_id = user.get("id")
    is_admin = is_admin_user(user)
    return {"email": user["email"], "is_admin": is_admin, "role": "admin" if is_admin else "member"}


@app.post("/signup", dependencies=[Depends(require_frontend)], include_in_schema=False)
async def signup(data: Credentials, request: Request, response: Response):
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
        response.delete_cookie(GUEST_COOKIE, httponly=True, samesite="lax")
        user = payload.get("user") or {}
        request.state.activity_member_id = user.get("id")
        is_admin = is_admin_user(user)
        return {
            "email": user.get("email", data.email),
            "confirmed": True,
            "is_admin": is_admin,
            "role": "admin" if is_admin else "member",
        }
    return {"email": data.email, "confirmed": False, "is_admin": False}


@app.get("/me", include_in_schema=False)
async def me(request: Request, naebiseo_access: str | None = Cookie(default=None)):
    if naebiseo_access:
        result = await auth_request("GET", "user", token=naebiseo_access)
        if result.is_success:
            user = result.json()
            is_admin = is_admin_user(user)
            return {"email": user["email"], "is_admin": is_admin, "role": "admin" if is_admin else "member"}
    if AuthService().verify_guest_token(request.cookies.get(GUEST_COOKIE)):
        return {"email": None, "is_admin": False, "role": "guest"}
    if naebiseo_access:
        raise HTTPException(401, "다시 로그인해 주세요.")
    raise HTTPException(401, "로그인해 주세요.")


@app.post("/visit", dependencies=[Depends(require_frontend)], include_in_schema=False)
async def record_visit(
    request: Request,
    response: Response,
    data: VisitRequest | None = None,
    naebiseo_visited: str | None = Cookie(default=None),
):
    # 활동 기록 미들웨어가 접속·화면 조회를 기록할 수 있게 화면 경로를 넘깁니다(daily_visits 집계와 별개).
    request.state.activity_page_path = data.path if data else None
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


@app.post("/logout", dependencies=[Depends(require_frontend)], include_in_schema=False)
async def logout(response: Response, naebiseo_access: str | None = Cookie(default=None)):
    if naebiseo_access:
        result = await auth_request("POST", "logout?scope=local", token=naebiseo_access)
        if not result.is_success and result.status_code not in (401, 403):
            raise HTTPException(502, "로그아웃에 실패했습니다. 다시 시도하세요.")
    response.delete_cookie(COOKIE, httponly=True, samesite="lax")
    response.delete_cookie(GUEST_COOKIE, httponly=True, samesite="lax")
    return {"ok": True}


@app.post("/chat", dependencies=[Depends(require_frontend), Depends(current_member_or_guest)], include_in_schema=False)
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
