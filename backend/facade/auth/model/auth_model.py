from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

# 접속자 신분: 비로그인 방문자 / 게스트 / 회원. DB 컬럼 activity_logs.actor_type 의 check 제약과 같아야 합니다.
ActorType = Literal["visitor", "guest", "member"]
# 회원 역할: DB 컬럼 member_profiles.role 의 check 제약과 같아야 합니다.
MemberRole = Literal["owner", "admin", "user"]
# 화면 캐릭터: frontend/lib/office-sprites.ts 의 CHARACTER_SPRITES 와 같아야 합니다.
CharacterKey = Literal["dog", "penguin", "fennec_fox", "cat"]


# POST /login, /signup 요청 스키마(backend/main.py 에서 이동). 지나치게 긴 입력은 Supabase 로 넘기기 전에 막습니다.
class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


# POST /auth/password 요청 스키마. Supabase Auth(bcrypt)는 72바이트까지만 비밀번호로 씁니다.
class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=72)


# POST /auth/google/start 응답 스키마: 브라우저가 이동할 Google 로그인 주소
class GoogleLoginStart(BaseModel):
    authorization_url: str


# POST /auth/google/callback 요청 스키마: Google 이 /auth/callback 주소에 붙여 준 값
class GoogleCallback(BaseModel):
    code: str = Field(min_length=1, max_length=2048)
    state: str = Field(min_length=1, max_length=128)


# 추가 인증을 마친 뒤 돌아갈 화면: /admin/owner, /admin/saju, /account
OwnerAccessReturn = Literal["owner", "saju", "account"]
# 추가 인증 방식: Cloudflare Access 이메일 인증번호 / Google OTP(Supabase TOTP). 환경 변수 OWNER_ACCESS_METHOD 로 고릅니다.
OwnerAccessMethod = Literal["cloudflare", "totp"]


# GET /auth/owner-access 응답 스키마: 필드명이 frontend/lib/owner-access-types.ts 와 같아야 합니다.
class OwnerAccessStatus(BaseModel):
    # false: 추가 인증 기능이 꺼진 상태
    required: bool
    # 남은 인증 시간(초). 0 이면 다시 인증해야 합니다.
    expires_in: int
    method: OwnerAccessMethod
    # true: 이 백엔드에서 등록을 마친 Google OTP 가 있음
    totp_registered: bool


# POST /auth/owner-access/start 요청·응답 스키마: 브라우저가 이동할 Cloudflare Access 주소
class OwnerAccessStart(BaseModel):
    return_to: OwnerAccessReturn


class OwnerAccessStartResult(BaseModel):
    authorization_url: str


# POST /auth/owner-access/callback 요청·응답 스키마: Cloudflare 가 /auth/owner-callback 주소에 붙여 준 값
class OwnerAccessCallback(BaseModel):
    code: str = Field(min_length=1, max_length=4096)
    state: str = Field(min_length=1, max_length=128)


class OwnerAccessResult(BaseModel):
    return_path: str


# POST /auth/owner-totp/verify(최고관리자 페이지 인증), /auth/owner-totp/confirm(새 OTP 등록 마무리) 요청 스키마
class OwnerTotpCode(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


# POST /auth/owner-totp/setup 요청 스키마: 지금 쓰는 OTP 번호와 서버 설정 코드 중 하나만 보냅니다.
class OwnerTotpSetup(BaseModel):
    code: str | None = Field(default=None, pattern=r"^[0-9]{6}$")
    setup_code: str | None = Field(default=None, min_length=1, max_length=256)

    @model_validator(mode="after")
    def exactly_one(self) -> Self:
        if (self.code is None) == (self.setup_code is None):
            raise ValueError("code 와 setup_code 중 하나만 필요합니다.")
        return self


# POST /auth/owner-totp/setup 응답 스키마: 등록할 때 한 번만 보여 주는 QR 코드(이미지 data URI)와 직접 입력용 키
class OwnerTotpSetupResult(BaseModel):
    qr_code: str
    secret: str


# POST /auth/owner-totp/confirm 응답 스키마
class OwnerTotpResult(BaseModel):
    totp_registered: Literal[True]


# POST /login, POST /auth/google/callback, POST /auth/password, GET /me 응답 스키마: 필드명이 frontend/store/auth-store.ts 의 MeResponse 와 같아야 합니다.
class SessionResult(BaseModel):
    email: str | None
    display_name: str
    role: Literal["owner", "admin", "user", "guest"]
    is_admin: bool
    character_key: CharacterKey | None
    # true: 임시 비밀번호 상태. 새 비밀번호로 바꾸기 전에는 회원 기능을 쓸 수 없습니다.
    must_change_password: bool


# POST /signup 응답 스키마. 가입해도 지정 회원으로 등록되기 전에는 로그인할 수 없어 항상 confirmed=False 입니다.
class SignupResult(BaseModel):
    email: str
    confirmed: Literal[False]
    is_admin: Literal[False]


# 인증된 회원 신분(내부 전달용). Facade 가 request.state.member 에 담아 Spoke 에 넘깁니다.
class MemberIdentity(BaseModel):
    user_id: str
    email: str
    role: MemberRole
    display_name: str
    character_key: CharacterKey | None
    must_change_password: bool
    # 이 회원의 활동 기록 가명(activity_logs.actor_key, m_ + HMAC 16자리). 비밀키가 없으면 None.
    # Spoke 가 '본인 이용 내역'만 조회할 수 있게 Facade 가 계산해 넘깁니다(비밀키는 넘기지 않음). API 응답으로 내보내지 않습니다.
    activity_key: str | None = None
    # Supabase 에 확인된 추가 인증 수단(MFA)이 하나라도 있는지. Supabase 의 비밀번호 변경 조건이 달라집니다.
    mfa_enabled: bool = False
    # 백엔드가 승인한 Google OTP 의 ID. 승인하지 않은 수단이 섞여 있으면 None 입니다. API 응답으로 내보내지 않습니다.
    totp_factor_id: str | None = None


# POST /auth/guest 응답 스키마: 필드명이 frontend/store/auth-store.ts 의 타입과 같아야 합니다.
class GuestSessionResult(BaseModel):
    role: Literal["guest"]


# 활동 기록용 가명 신분(내부 전달용, API 응답으로 내보내지 않습니다).
# 원래 값(사용자 ID, 쿠키 값)은 담지 않고 HMAC 가명만 담습니다.
class ActorIdentity(BaseModel):
    actor_type: ActorType
    actor_key: str
    visitor_key: str
