from typing import Literal

from pydantic import BaseModel, Field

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


# GET /auth/owner-access 응답 스키마: 필드명이 frontend/lib/owner-access-types.ts 와 같아야 합니다.
class OwnerAccessStatus(BaseModel):
    # false: 추가 인증 기능이 꺼진 상태
    required: bool
    # 남은 인증 시간(초). 0 이면 다시 인증해야 합니다.
    expires_in: int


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


# POST /auth/guest 응답 스키마: 필드명이 frontend/store/auth-store.ts 의 타입과 같아야 합니다.
class GuestSessionResult(BaseModel):
    role: Literal["guest"]


# 활동 기록용 가명 신분(내부 전달용, API 응답으로 내보내지 않습니다).
# 원래 값(사용자 ID, 쿠키 값)은 담지 않고 HMAC 가명만 담습니다.
class ActorIdentity(BaseModel):
    actor_type: ActorType
    actor_key: str
    visitor_key: str
