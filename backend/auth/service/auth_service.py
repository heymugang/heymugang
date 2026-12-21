import hashlib
import hmac
import os
import re
import secrets
import time

from fastapi import HTTPException

from ..model.auth_model import ActorIdentity
from ..repository.auth_repository import AuthRepository

# 쿠키 이름: ACCESS_COOKIE 는 backend/main.py 의 COOKIE 와 같아야 합니다.
ACCESS_COOKIE = "naebiseo_access"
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
