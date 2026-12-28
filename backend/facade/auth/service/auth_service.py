import base64
import binascii
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
from collections.abc import Mapping
from typing import Any, get_args

from fastapi import HTTPException

from ...config.facade_config import ACCESS_COOKIE, refresh_env
from ..model.auth_model import ActorIdentity, CharacterKey, Credentials, MemberIdentity, PasswordChange
from ..repository.access_repository import AccessRepository
from ..repository.auth_repository import AuthRepository
from ..repository.owner_totp_repository import METADATA_KEY

logger = logging.getLogger("uvicorn.error")

GUEST_COOKIE = "naebiseo_guest"
VISITOR_COOKIE = "naebiseo_vid"
GUEST_SESSION_SECONDS = 24 * 60 * 60
VISITOR_COOKIE_SECONDS = 180 * 24 * 60 * 60
HASH_SECRET_ENV = "ACTIVITY_HASH_SECRET"
VISITOR_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{32}$")
# Authorization 헤더에 넣을 수 있는 글자만 토큰으로 인정합니다(RFC 6750). 깨진 쿠키는 로그인하지 않은 것으로 봅니다.
ACCESS_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9._~+/=-]{1,8192}")
GUEST_TOKEN_PATTERN = re.compile(r"^([A-Za-z0-9_-]{32})\.(\d{10})\.([0-9a-f]{32})$")

# 역할(RBAC): 사용자 UUID 기준으로 member_profiles.role 에 저장합니다. 게스트는 DB 에 없습니다.
ROLE_OWNER = "owner"
ROLE_ADMIN = "admin"
ROLE_USER = "user"
MEMBER_ROLES = frozenset({ROLE_OWNER, ROLE_ADMIN, ROLE_USER})
STAFF_ROLES = frozenset({ROLE_OWNER, ROLE_ADMIN})
GUEST_DISPLAY_NAME = "게스트"

# 무차별 로그인 방지: 같은 이메일+IP 는 15분에 5회, 같은 IP 는 15분에 20회 실패하면 잠시 막습니다.
# 이메일만으로 세지 않아서, 다른 IP 의 공격자가 남의 계정(최고관리자 포함)을 잠글 수 없습니다.
LOGIN_WINDOW_SECONDS = 15 * 60
LOGIN_ACCOUNT_LIMIT = 5
LOGIN_IP_LIMIT = 20
# 로그인 실패는 이유(비밀번호 오류·허용되지 않은 계정)와 관계없이 같은 문구로 답해 계정 존재 여부를 알 수 없게 합니다.
LOGIN_FAILED_MESSAGE = "이메일 또는 비밀번호를 확인하세요."
# 공개 회원가입: 기본값은 중단. 다시 열 때는 백엔드 환경 변수 PUBLIC_SIGNUP_ENABLED=true 와 Supabase 가입 허용을 함께 켭니다.
SIGNUP_ENABLED_ENV = "PUBLIC_SIGNUP_ENABLED"
# Supabase Auth(bcrypt)가 비밀번호로 쓰는 최대 길이
PASSWORD_MAX_BYTES = 72


class AuthService:
    """Use case: 로그인·회원 권한 판별, 게스트 세션 발급·검증, 접속자 신분 판별과 가명 처리.

    - 권한은 프론트엔드가 보낸 값이 아니라, Supabase 가 검증한 토큰의 사용자 UUID 로 member_profiles 를 조회해 정합니다.
    - 프로필이 없거나, 로그인이 막혀 있거나, 조회에 실패하면 회원으로 인정하지 않습니다(기본 거부).
    - 비밀키(ACTIVITY_HASH_SECRET)는 서버 환경 변수에서만 읽고 응답·로그로 내보내지 않습니다.
    - 사용자 ID·쿠키 원본 값은 저장하지 않고 HMAC 가명(m_/g_/v_ + 16자리)으로만 바꿔 넘깁니다.
    """

    def __init__(self, repository: AuthRepository | None = None, access_repository: AccessRepository | None = None):
        self.repository = repository or AuthRepository()
        self.access_repository = access_repository or AccessRepository()

    # ---------- 회원 권한 판별 ----------

    @staticmethod
    def is_valid_access_token(value: str | None) -> bool:
        return bool(value and ACCESS_TOKEN_PATTERN.fullmatch(value))

    async def resolve_member(self, user: dict) -> MemberIdentity | None:
        """Supabase 가 검증한 사용자 정보로 회원 프로필을 찾습니다. 로그인 허용 목록에 없으면 None 입니다."""
        user_id = str(user.get("id") or "")
        if not user_id:
            return None
        profile = await self.access_repository.find_profile(user_id)
        if not profile or profile.get("login_allowed") is not True or profile.get("role") not in MEMBER_ROLES:
            return None
        character_key = profile.get("character_key")
        verified = [
            factor.get("id") for factor in user.get("factors") or [] if factor.get("status") == "verified"
        ]
        # app_metadata 는 service_role 만 바꿀 수 있습니다(OwnerTotpService.confirm 이 기록).
        approved = ((user.get("app_metadata") or {}).get(METADATA_KEY) or {}).get("factor_id")
        return MemberIdentity(
            user_id=user_id,
            email=str(user.get("email") or ""),
            role=profile["role"],
            display_name=str(profile.get("display_name") or ""),
            character_key=character_key if character_key in get_args(CharacterKey) else None,
            must_change_password=profile.get("must_change_password") is not False,
            activity_key=self.member_activity_key(user_id),
            mfa_enabled=bool(verified),
            totp_factor_id=approved if approved and verified == [approved] else None,
        )

    def member_activity_key(self, user_id: str) -> str | None:
        """활동 기록(resolve_actor)과 같은 회원 가명. 비밀키가 없으면 None(활동 기록도 남지 않는 상태)."""
        return self.pseudonym("m", user_id) if self._secret() else None

    @staticmethod
    def token_claims(token: str) -> dict[str, Any]:
        """JWT 의 내용만 읽습니다(서명은 확인하지 않음). 발급처에서 직접 받았거나 Supabase 가 검증한 토큰에만 씁니다."""
        parts = token.split(".")
        if len(parts) != 3:
            return {}
        try:
            payload = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
        except (binascii.Error, ValueError):
            return {}
        return payload if isinstance(payload, dict) else {}

    async def _session_member(self, access_token: str, user: dict) -> MemberIdentity | None:
        """Supabase 가 검증한 세션의 회원. OWNER·ADMIN 의 Google 세션은 인정하지 않습니다.

        이 백엔드를 거치지 않고 Supabase 에서 직접 받은 Google 세션도 여기서 막습니다(관리자는 이메일 로그인만 사용).
        """
        member = await self.resolve_member(user)
        if member and member.role in STAFF_ROLES:
            methods = self.token_claims(access_token).get("amr") or []
            if any(isinstance(entry, dict) and entry.get("method") == "oauth" for entry in methods):
                return None
        return member

    async def authenticate(self, access_token: str | None) -> MemberIdentity:
        """회원 전용·관리자 API 의 입구 검사: 토큰 서명·만료(Supabase 검증) + 로그인 허용 목록."""
        if not access_token:
            raise HTTPException(401, "로그인해 주세요.")
        if not self.is_valid_access_token(access_token):
            raise HTTPException(401, "다시 로그인해 주세요.")
        result = await self.repository.auth_api("GET", "user", token=access_token)
        if not result.is_success:
            raise HTTPException(401, "다시 로그인해 주세요.")
        member = await self._session_member(access_token, result.json())
        if not member:
            # 기존 세션이 남아 있어도 허용 목록에서 빠졌으면 바로 막습니다.
            raise HTTPException(401, "다시 로그인해 주세요.")
        return member

    @staticmethod
    def member_result(member: MemberIdentity) -> dict:
        return {
            "email": member.email,
            "display_name": member.display_name,
            "role": member.role,
            "is_admin": member.role in STAFF_ROLES,
            "character_key": member.character_key,
            "must_change_password": member.must_change_password,
        }

    @staticmethod
    def guest_result() -> dict:
        return {
            "email": None,
            "display_name": GUEST_DISPLAY_NAME,
            "role": "guest",
            "is_admin": False,
            "character_key": None,
            "must_change_password": False,
        }

    # ---------- 로그인·회원가입·로그아웃·현재 사용자 ----------

    @staticmethod
    def client_ip(headers: Mapping[str, str], client_host: str) -> str:
        # Vercel 은 x-real-ip / x-forwarded-for 를 실제 접속 IP 로 덮어씁니다. 그 밖의 환경에서는 접속자가 꾸며 보낼 수 있어 믿지 않습니다.
        forwarded = ""
        if os.getenv("VERCEL"):
            forwarded = headers.get("x-real-ip") or headers.get("x-forwarded-for", "").split(",")[0]
        return forwarded.strip() or client_host or "unknown"

    async def login(self, data: Credentials, client_ip: str) -> tuple[dict, MemberIdentity]:
        """성공하면 (Supabase 세션, 회원 신분)을 돌려줍니다. 토큰은 Controller 가 HttpOnly 쿠키로만 내려줍니다."""
        email = data.email.strip().lower()
        session = await self._password_session(email, data.password, client_ip, 401, LOGIN_FAILED_MESSAGE)
        member = await self.resolve_member(session.get("user") or {})
        if not member:
            # 비밀번호가 맞아도 지정되지 않았거나 차단된 계정이면 방금 받은 세션을 바로 폐기합니다.
            await self._revoke_session(session.get("access_token"))
            await self.access_repository.fail_attempt(*self._attempt_keys(email, client_ip))
            raise HTTPException(401, LOGIN_FAILED_MESSAGE)

        await self.access_repository.release_attempt(*self._attempt_keys(email, client_ip), clear_account=True)
        return session, member

    def _attempt_keys(self, email: str, client_ip: str) -> tuple[str, str]:
        # 이메일·IP 원문은 저장하지 않고 HMAC 값으로만 셉니다(비밀키가 없으면 _sign 이 503 으로 거부).
        return self.pseudonym("l", f"{email}|{client_ip}"), self.pseudonym("i", client_ip)

    async def _password_session(
        self, email: str, password: str, client_ip: str, failed_status: int, failed_message: str
    ) -> dict:
        """비밀번호를 Supabase 로 확인해 새 세션을 받습니다. 로그인과 비밀번호 변경이 같은 시도 횟수 제한을 씁니다.

        시도는 비밀번호 확인 전에 먼저 기록되므로, 성공한 뒤 호출한 쪽에서 release_attempt 로 되돌립니다.
        """
        account_key, ip_key = self._attempt_keys(email, client_ip)
        if await self.access_repository.begin_attempt(
            account_key, ip_key, LOGIN_WINDOW_SECONDS, LOGIN_ACCOUNT_LIMIT, LOGIN_IP_LIMIT
        ):
            raise HTTPException(429, "로그인 시도가 너무 많습니다. 15분 뒤에 다시 시도해 주세요.")

        try:
            result = await self.repository.auth_api(
                "POST", "token?grant_type=password", body={"email": email, "password": password}
            )
        except HTTPException:
            # 인증 서버 장애는 비밀번호 오류가 아니므로 실패 횟수에 넣지 않습니다.
            await self.access_repository.release_attempt(account_key, ip_key, clear_account=False)
            raise
        if not result.is_success:
            await self.access_repository.fail_attempt(account_key, ip_key)
            raise HTTPException(failed_status, failed_message)
        return result.json()

    async def change_password(
        self, member: MemberIdentity, data: PasswordChange, client_ip: str
    ) -> tuple[dict, MemberIdentity]:
        """본인 비밀번호 변경: 현재 비밀번호 확인 → 변경 → 임시 비밀번호 상태 해제 → 다른 기기의 세션 폐기."""
        if data.new_password == data.current_password:
            raise HTTPException(400, "현재 비밀번호와 다른 비밀번호를 입력해 주세요.")
        if len(data.new_password.encode()) > PASSWORD_MAX_BYTES:
            raise HTTPException(400, "비밀번호가 너무 깁니다. 더 짧은 비밀번호를 입력해 주세요.")
        email = member.email.strip().lower()
        session = await self._password_session(
            email, data.current_password, client_ip, 400, "현재 비밀번호를 확인해 주세요."
        )
        await self.access_repository.release_attempt(*self._attempt_keys(email, client_ip), clear_account=True)
        if member.mfa_enabled:
            return await self._change_mfa_password(member, email, data.new_password)
        token = session["access_token"]
        # current_password: Supabase 의 '변경 시 현재 비밀번호 요구' 설정이 켜져 있어도 동작하도록 함께 보냅니다.
        result = await self.repository.auth_api(
            "PUT", "user", token=token,
            body={"password": data.new_password, "current_password": data.current_password},
        )
        if not result.is_success:
            raise HTTPException(400, "사용할 수 없는 비밀번호입니다. 더 복잡한 비밀번호를 입력해 주세요.")
        await self.access_repository.complete_password_change(member.user_id)
        try:
            await self.repository.auth_api("POST", "logout?scope=others", token=token)
        except HTTPException as error:
            # 비밀번호는 이미 바뀌었으므로 요청은 성공으로 끝냅니다.
            logger.warning("other sessions revoke failed: status=%s", error.status_code)
        return session, member.model_copy(update={"must_change_password": False})

    async def _change_mfa_password(
        self, member: MemberIdentity, email: str, new_password: str
    ) -> tuple[dict, MemberIdentity]:
        """OTP 를 등록한 회원: Supabase 는 aal2 세션에서만 본인 변경을 받는데, 방금 받은 세션은 aal1 입니다.

        현재 비밀번호와 추가 인증은 이미 확인했으므로 Admin API 로 바꿉니다(Supabase 가 모든 세션을 함께 폐기).
        """
        await self.access_repository.update_auth_user(member.user_id, {"password": new_password})
        await self.access_repository.complete_password_change(member.user_id)
        result = await self.repository.auth_api(
            "POST", "token?grant_type=password", body={"email": email, "password": new_password}
        )
        if not result.is_success:
            raise HTTPException(401, "비밀번호를 변경했습니다. 새 비밀번호로 다시 로그인해 주세요.")
        return result.json(), member.model_copy(update={"must_change_password": False})

    async def _revoke_session(self, access_token: str | None) -> None:
        if access_token:
            await self.repository.auth_api("POST", "logout?scope=global", token=access_token)

    @staticmethod
    def signup_enabled() -> bool:
        refresh_env()
        return os.getenv(SIGNUP_ENABLED_ENV, "").strip().lower() == "true"

    async def signup(self, data: Credentials) -> None:
        """공개 회원가입. 다시 열어도 member_profiles 에 등록되기 전에는 로그인할 수 없습니다."""
        if not self.signup_enabled():
            raise HTTPException(403, "현재 회원가입을 받지 않습니다. 게스트로 이용해 주세요.")
        result = await self.repository.auth_api(
            "POST", "signup", body={"email": data.email.strip().lower(), "password": data.password}
        )
        if not result.is_success:
            # Supabase 원문 오류(가입 여부 등)는 내보내지 않습니다.
            raise HTTPException(400, "회원가입에 실패했습니다. 입력 내용을 확인해 주세요.")

    async def logout(self, access_token: str | None) -> None:
        if self.is_valid_access_token(access_token):
            result = await self.repository.auth_api("POST", "logout?scope=local", token=access_token)
            if not result.is_success and result.status_code not in (401, 403):
                raise HTTPException(502, "로그아웃에 실패했습니다. 다시 시도하세요.")

    async def read_me(self, access_token: str | None, guest_cookie: str | None) -> dict:
        if self.is_valid_access_token(access_token):
            result = await self.repository.auth_api("GET", "user", token=access_token)
            if result.is_success:
                member = await self._session_member(access_token, result.json())
                if member:
                    return self.member_result(member)
        if self.verify_guest_token(guest_cookie):
            return self.guest_result()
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
        if access_token:
            try:
                await self.authenticate(access_token)
            except HTTPException as error:
                # 만료됐거나 허용 목록에서 빠진 세션이면 게스트로 시작할 수 있습니다.
                if error.status_code != 401:
                    raise
            else:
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

        if not member_user_id and self.is_valid_access_token(access_token):
            member_user_id = await self.repository.find_user_id(access_token)
        if member_user_id:
            return ActorIdentity(actor_type="member", actor_key=self.pseudonym("m", member_user_id), visitor_key=visitor_key)

        guest = self.verify_guest_token(guest_token) or self.verify_guest_token(guest_cookie)
        if guest:
            return ActorIdentity(actor_type="guest", actor_key=self.pseudonym("g", guest), visitor_key=visitor_key)

        return ActorIdentity(actor_type="visitor", actor_key=visitor_key, visitor_key=visitor_key)
