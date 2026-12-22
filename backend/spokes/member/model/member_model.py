from typing import Literal

from pydantic import BaseModel, Field

# 회원 관리 API 계약: 필드명이 frontend/lib/member-types.ts 의 타입과 같아야 합니다.
# 역할 값은 DB 컬럼 member_profiles.role 의 check 제약과 같아야 합니다.
MemberRole = Literal["owner", "admin", "user"]
# 회원 관리 화면에서 지정할 수 있는 역할. OWNER 는 지정·변경할 수 없습니다.
AssignableRole = Literal["admin", "user"]
# 화면 캐릭터: DB 컬럼 member_profiles.character_key 에 저장합니다.
CharacterKey = Literal["dog", "penguin", "fennec_fox", "cat"]

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
# Supabase Auth(bcrypt)는 72바이트까지만 비밀번호로 씁니다.
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 72


class MemberItem(BaseModel):
    user_id: str
    email: str
    real_name: str | None
    display_name: str
    # None: member_profiles 에 없는 기존 계정(지정되지 않아 로그인 불가)
    role: MemberRole | None
    team_name: str | None
    character_key: CharacterKey | None
    login_allowed: bool
    must_change_password: bool
    created_at: str | None
    last_sign_in_at: str | None


class MemberList(BaseModel):
    items: list[MemberItem]
    total_count: int


# 이미 있는 계정을 지정 회원으로 등록(계정·비밀번호는 그대로 두고 프로필만 추가)
class MemberRegister(BaseModel):
    real_name: str = Field(min_length=1, max_length=50)
    role: AssignableRole = "user"
    team_name: str | None = Field(default=None, max_length=50)


# 새 계정 생성. password 는 최초 로그인용 임시 비밀번호이며 응답·로그·DB 테이블에 남기지 않습니다.
class MemberCreate(MemberRegister):
    email: str = Field(max_length=254, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)


class MemberRoleUpdate(BaseModel):
    role: AssignableRole


class MemberLoginAccessUpdate(BaseModel):
    login_allowed: bool


class MemberPasswordReset(BaseModel):
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)


class MemberActionResult(BaseModel):
    user_id: str
    ok: Literal[True]
