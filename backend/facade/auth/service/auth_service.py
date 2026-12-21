import hashlib
import hmac
import os
import re
import secrets
import time

from fastapi import HTTPException

from ...config.facade_config import ACCESS_COOKIE, refresh_env
from ..model.auth_model import ActorIdentity, Credentials
from ..repository.auth_repository import AuthRepository

GUEST_COOKIE = "naebiseo_guest"
VISITOR_COOKIE = "naebiseo_vid"
GUEST_SESSION_SECONDS = 24 * 60 * 60
VISITOR_COOKIE_SECONDS = 180 * 24 * 60 * 60
HASH_SECRET_ENV = "ACTIVITY_HASH_SECRET"
VISITOR_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{32}$")
GUEST_TOKEN_PATTERN = re.compile(r"^([A-Za-z0-9_-]{32})\.(\d{10})\.([0-9a-f]{32})$")


class AuthService:
    """Use case: 게스트 세션 발급·검증, 접속자 신분 판별과 가명 처리.

    - 비밀키(ACTIVITY_HASH_SECRET)는 서버 환경 변수에서만 읽고 응답·로그로 내보내지 않습니다.
    - 사용자 ID·쿠키 원본 값은 저장하지 않고 HMAC 가명(m_/g_/v_ + 16자리)으로만 바꿔 넘깁니다.
    """

    def __init__(self, repository: AuthRepository | None = None):
        self.repository = repository or AuthRepository()

    # ---------- 관리자 판별(backend/main.py 에서 이동) ----------

    @staticmethod
    def get_admin_emails() -> set[str]:
        refresh_env()
        raw = os.getenv("ADMIN_EMAILS", "")
        return {item.strip().lower() for item in raw.split(",") if item.strip()}

    @staticmethod
    def is_admin_user(user: dict) -> bool:
        app_meta = user.get("app_metadata") or {}
        if app_meta.get("role") == "admin":
            return True
        email = (user.get("email") or "").strip().lower()
        return bool(email and email in AuthService.get_admin_emails())

    @staticmethod
    def member_result(user: dict, email: str) -> dict:
        is_admin = AuthService.is_admin_user(user)
        return {"email": email, "is_admin": is_admin, "role": "admin" if is_admin else "member"}

    # ---------- 로그인·회원가입·로그아웃·현재 사용자(backend/main.py 에서 이동, 응답 그대로) ----------

    async def login(self, data: Credentials) -> dict:
        """성공하면 Supabase 세션(토큰 포함)을 돌려줍니다. 토큰은 Controller 가 HttpOnly 쿠키로만 내려줍니다."""
        result = await self.repository.auth_api("POST", "token?grant_type=password", body=data.model_dump())
        if not result.is_success:
            raise HTTPException(401, "이메일 또는 비밀번호를 확인하세요.")
        return result.json()

    async def signup(self, data: Credentials) -> dict:
        result = await self.repository.auth_api("POST", "signup", body=data.model_dump())
        payload = result.json()
        if not result.is_success:
            detail = (
                payload.get("msg")
                or payload.get("error_description")
                or payload.get("message")
                or "회원가입에 실패했습니다."
            )
            raise HTTPException(result.status_code, detail)
        return payload

    async def logout(self, access_token: str | None) -> None:
        if access_token:
            result = await self.repository.auth_api("POST", "logout?scope=local", token=access_token)
            if not result.is_success and result.status_code not in (401, 403):
                raise HTTPException(502, "로그아웃에 실패했습니다. 다시 시도하세요.")

    async def read_me(self, access_token: str | None, guest_cookie: str | None) -> dict:
        if access_token:
            result = await self.repository.auth_api("GET", "user", token=access_token)
            if result.is_success:
                user = result.json()
                return self.member_result(user, user["email"])
        if self.verify_guest_token(guest_cookie):
            return {"email": None, "is_admin": False, "role": "guest"}
        if access_token:
            raise HTTPException(401, "다시 로그인해 주세요.")
        raise HTTPException(401, "로그인해 주세요.")

    @staticmethod
    def _secret() -> bytes | None:
        value = os.getenv(HASH_SECRET_ENV, "").strip()
        return value.encode() if len(value) >= 32 else None

    def _sign(self, message: str) -> str:
        secret = self._secret()
        if not secret:
            raise HTTPException(503, "게스트 기능 설정이 준비되지 않았습니다. 관리자에게 문의해 주세요.")
        return hmac.new(secret, message.encode(), hashlib.sha256).hexdigest()

    def pseudonym(self, prefix: str, raw_value: str) -> str:
        return f"{prefix}_{self._sign(f'{prefix}:{raw_value}')[:16]}"

    # ---------- 익명 방문자 식별자 ----------

    @staticmethod
    def new_visitor_id() -> str:
        return secrets.token_urlsafe(24)

    @staticmethod
    def is_valid_visitor_id(value: str | None) -> bool:
        return bool(value and VISITOR_ID_PATTERN.match(value))

    # ---------- 게스트 세션 ----------

    def issue_guest_token(self) -> str:
        token = secrets.token_urlsafe(24)
        issued_at = str(int(time.time()))
        return f"{token}.{issued_at}.{self._sign(f'guest:{token}.{issued_at}')[:32]}"

    def verify_guest_token(self, value: str | None) -> str | None:
        """서명과 유효 시간(24시간)이 맞으면 게스트 세션 값을, 아니면 None 을 돌려줍니다."""
        match = GUEST_TOKEN_PATTERN.match(value or "")
        if not match or not self._secret():
            return None
        token, issued_at, signature = match.groups()
        expected = self._sign(f"guest:{token}.{issued_at}")[:32]
        if not hmac.compare_digest(signature, expected):
            return None
        if time.time() - int(issued_at) > GUEST_SESSION_SECONDS:
            return None
        return token

    async def start_guest(self, access_token: str | None) -> str:
        if access_token and await self.repository.find_user_id(access_token):
            raise HTTPException(409, "이미 회원으로 로그인되어 있습니다.")
        return self.issue_guest_token()

    # ---------- 접속자 신분 판별(활동 기록용) ----------

    async def resolve_actor(
        self,
        *,
        visitor_id: str | None,
        access_token: str | None = None,
        guest_cookie: str | None = None,
        member_user_id: str | None = None,
        guest_token: str | None = None,
    ) -> ActorIdentity | None:
        """우선순위: 이번 요청에서 확인된 회원·게스트 > 로그인 쿠키 > 게스트 쿠키 > 익명 방문자.

        비밀키가 없거나 방문자 식별자가 없으면 기록하지 않습니다(None).
        """
        if not self._secret() or not self.is_valid_visitor_id(visitor_id):
            return None
        visitor_key = self.pseudonym("v", str(visitor_id))

        if not member_user_id and access_token:
            member_user_id = await self.repository.find_user_id(access_token)
        if member_user_id:
            return ActorIdentity(actor_type="member", actor_key=self.pseudonym("m", member_user_id), visitor_key=visitor_key)

        guest = self.verify_guest_token(guest_token) or self.verify_guest_token(guest_cookie)
        if guest:
            return ActorIdentity(actor_type="guest", actor_key=self.pseudonym("g", guest), visitor_key=visitor_key)

        return ActorIdentity(actor_type="visitor", actor_key=visitor_key, visitor_key=visitor_key)
