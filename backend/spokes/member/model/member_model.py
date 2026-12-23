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


# 초대 메일 상태(최근 초대 1건 기준). not_sent 는 초대 기록이 없을 때만 씁니다.
# pending: 발송 중 / sent: 발송됨(링크 유효) / failed: 발송 실패 / expired: 링크 만료 / used: 비밀번호 설정 완료 / revoked: 무효화
InvitationStatus = Literal["not_sent", "pending", "sent", "failed", "expired", "used", "revoked"]


class MemberInvitation(BaseModel):
    status: InvitationStatus
    sent_at: str | None
    expires_at: str | None
    used_at: str | None
    # Resend 가 알려 준 최근 전달 이벤트(예: delivered, bounced). 상태 확인 API 에서만 채웁니다.
    delivery_event: str | None = None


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
    # None: 초대 기능 DB 설정(20261224_member_invitations.sql) 전이라 확인할 수 없음
    invitation: MemberInvitation | None = None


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


# ---------- 초대 메일(최고관리자) ----------

class InvitationPreview(BaseModel):
    """미리보기용 메일. 링크 자리에는 동작하지 않는 예시 주소가 들어가며 토큰을 만들지 않습니다."""
    role: AssignableRole
    subject: str
    html: str


class InvitationSendResult(BaseModel):
    user_id: str
    invitation: MemberInvitation


# ---------- 최초 비밀번호 설정(링크를 받은 회원, 로그인 전) ----------

# 링크 토큰: secrets.token_urlsafe(32) 형식(43자). 응답·로그에 남기지 않습니다.
INVITATION_TOKEN_PATTERN = r"^[A-Za-z0-9_-]{43}$"


class InvitationTokenRequest(BaseModel):
    token: str = Field(max_length=64)


class InvitationInfo(BaseModel):
    """링크 확인 결과. 링크를 받은 본인에게 어느 계정의 비밀번호를 정하는지 보여 주는 최소 정보만 담습니다."""
    email: str
    display_name: str
    role: AssignableRole
    expires_at: str


class InvitationComplete(InvitationTokenRequest):
    new_password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)
    password_confirmation: str = Field(max_length=PASSWORD_MAX_LENGTH)


class InvitationCompleteResult(BaseModel):
    ok: Literal[True]


# ---------- 마이페이지(로그인한 회원 본인) ----------

# 활동 기록 서비스 이름: DB 컬럼 activity_logs.service 의 check 제약과 같아야 합니다.
ActivityServiceName = Literal["home", "titanic", "saju", "cctv", "chat", "feature", "auth", "admin", "other"]
ActivityKind = Literal["service_use", "page_view", "login"]


class MyServiceUsage(BaseModel):
    service: ActivityServiceName
    # 기능 사용(예: 채팅 질문, 생존 예측 실행) 횟수
    use_count: int
    # 화면 방문 횟수(새로고침 중복은 30분 단위로 한 번만 셉니다)
    view_count: int
    last_used_at: str | None


class MyActivity(BaseModel):
    service: ActivityServiceName
    activity_type: ActivityKind
    occurred_at: str


class MyPage(BaseModel):
    """본인 정보만 담습니다. 본명·팀·다른 회원 정보·내부 ID 는 넣지 않습니다(본명은 최고관리자 회원 관리 화면 전용)."""
    email: str
    display_name: str
    role: MemberRole
    character_key: CharacterKey | None
    created_at: str | None
    last_sign_in_at: str | None
    # False: 활동 기록 설정(비밀키·테이블)이 없어 이용 내역을 확인할 수 없음
    usage_available: bool
    services: list[MyServiceUsage]
    recent_activities: list[MyActivity]
