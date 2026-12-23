import asyncio
from datetime import datetime, timezone
from typing import Any, NoReturn, get_args

from fastapi import HTTPException

from ..model.member_model import (
    PASSWORD_MAX_LENGTH,
    AssignableRole,
    CharacterKey,
    MemberActionResult,
    MemberCreate,
    MemberInvitation,
    MemberItem,
    MemberList,
    MemberRegister,
)
from ..repository.member_repository import MemberRepository, MemberRuleError

# 표시 이름(이메일 도메인 이름) → 캐릭터. 여기에 없는 회원은 캐릭터가 없습니다(null).
CHARACTERS: dict[str, CharacterKey] = {
    "heymugang": "dog",
    "kwonsee": "penguin",
    "kivikibi": "fennec_fox",
    "askdamby": "cat",
}
# co.kr 처럼 두 단계로 된 확장자의 앞부분
SECOND_LEVEL_SUFFIXES = {"co", "or", "ne", "re", "pe", "go", "ac", "com", "net", "org"}
ROLE_ORDER = {"owner": 0, "admin": 1, "user": 2}
RULE_ERRORS: dict[str, tuple[int, str]] = {
    "actor_not_owner": (403, "최고관리자 권한이 필요합니다."),
    "target_is_owner": (403, "최고관리자 계정은 변경할 수 없습니다."),
    "self_change": (403, "본인 계정의 권한은 변경할 수 없습니다."),
    "invalid_role": (422, "지정할 수 없는 권한입니다."),
    "not_found": (404, "등록된 회원이 아닙니다."),
    "already_registered": (409, "이미 등록된 회원입니다."),
    "email_exists": (409, "이미 있는 계정입니다. 회원 목록에서 기존 계정을 등록해 주세요."),
    "weak_password": (400, "사용할 수 없는 비밀번호입니다. 더 복잡한 비밀번호를 입력해 주세요."),
    "login_blocked": (409, "로그인이 차단된 회원에게는 초대 메일을 보낼 수 없습니다."),
    "invitation_not_needed": (
        409, "이미 비밀번호를 설정한 회원입니다. 비밀번호를 잊었다면 임시 비밀번호 재설정을 이용해 주세요."
    ),
    "not_ready": (503, "초대 메일 기능의 DB 설정이 아직 적용되지 않았습니다."),
    "invitation_too_soon": (429, "방금 초대 메일을 보냈습니다. 30초 뒤에 다시 시도해 주세요."),
}


def parse_time(value: Any) -> datetime | None:
    """Supabase 가 돌려준 ISO 시각 문자열 → datetime(UTC 기준 비교용). 읽을 수 없으면 None."""
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def invitation_status(row: dict[str, Any] | None, now: datetime) -> MemberInvitation:
    """초대 기록 1건 → 화면에 보여 줄 상태. 사용 > 무효화 > 실패 > 만료 > 발송 중 > 발송됨 순으로 판단합니다."""
    if not row:
        return MemberInvitation(status="not_sent", sent_at=None, expires_at=None, used_at=None)
    expires_at = parse_time(row.get("expires_at"))
    if row.get("used_at"):
        status = "used"
    elif row.get("delivery_status") == "failed":
        status = "failed"
    elif row.get("revoked_at"):
        status = "revoked"
    elif expires_at is None or expires_at <= now:
        status = "expired"
    elif row.get("delivery_status") == "pending":
        status = "pending"
    else:
        status = "sent"
    return MemberInvitation(
        status=status, sent_at=row.get("sent_at"), expires_at=row.get("expires_at"), used_at=row.get("used_at"),
    )


class MemberService:
    """Use case: 지정 회원 목록·등록·권한 변경·로그인 허용/차단·임시 비밀번호 재설정(최고관리자 전용).

    actor_id 는 Facade 가 확인한 요청자 UUID 입니다. 최고관리자 여부와 OWNER 보호는 Facade 와 DB 함수가 함께 검사합니다.
    """

    def __init__(self, repository: MemberRepository | None = None):
        self.repository = repository or MemberRepository()

    @staticmethod
    def display_name(email: str) -> str:
        """이메일 도메인에서 확장자를 뺀 이름. 예: name@kwonsee.com → Kwonsee, name@abc.co.kr → Abc"""
        labels = [label for label in email.rsplit("@", 1)[-1].lower().split(".") if label]
        if len(labels) > 2 and len(labels[-1]) == 2 and labels[-2] in SECOND_LEVEL_SUFFIXES:
            labels = labels[:-1]
        name = labels[-2] if len(labels) > 1 else labels[0]
        return name[:1].upper() + name[1:]

    @staticmethod
    def _raise_rule(error: MemberRuleError) -> NoReturn:
        status, message = RULE_ERRORS.get(error.code, (502, "회원 정보를 처리하지 못했습니다."))
        raise HTTPException(status, message) from None

    @staticmethod
    def _clean_name(value: str) -> str:
        name = value.strip()
        if not name:
            raise HTTPException(422, "이름을 입력해 주세요.")
        return name

    @staticmethod
    def _check_password(password: str) -> None:
        if len(password.encode()) > PASSWORD_MAX_LENGTH:
            raise HTTPException(400, "비밀번호가 너무 깁니다. 더 짧은 비밀번호를 입력해 주세요.")

    async def _call_rule(self, function_name: str, params: dict[str, Any]) -> None:
        try:
            await self.repository.call_rule(function_name, params)
        except MemberRuleError as error:
            self._raise_rule(error)

    def _to_item(
        self, user: dict[str, Any], profile: dict[str, Any] | None, invitation: MemberInvitation | None = None
    ) -> MemberItem:
        email = str(user.get("email") or "")
        row = profile or {}
        character_key = row.get("character_key")
        return MemberItem(
            user_id=str(user["id"]),
            email=email,
            real_name=row.get("real_name"),
            display_name=row.get("display_name") or (self.display_name(email) if "@" in email else ""),
            role=row.get("role"),
            team_name=row.get("team_name"),
            character_key=character_key if character_key in get_args(CharacterKey) else None,
            login_allowed=row.get("login_allowed") is True,
            must_change_password=row.get("must_change_password") is True,
            created_at=user.get("created_at"),
            last_sign_in_at=user.get("last_sign_in_at"),
            invitation=invitation,
        )

    async def list_members(self) -> MemberList:
        users, profiles, invitations = await asyncio.gather(
            self.repository.find_users(), self.repository.find_profiles(), self.repository.find_invitations()
        )
        by_id = {str(row["user_id"]): row for row in profiles}
        # 초대 기록은 최근 순으로 오므로 회원마다 첫 행이 최근 초대입니다. 테이블이 없으면(None) 상태를 비워 둡니다.
        latest: dict[str, dict[str, Any]] = {}
        for row in invitations or []:
            latest.setdefault(str(row["user_id"]), row)
        now = datetime.now(timezone.utc)

        def invitation_of(user_id: str) -> MemberInvitation | None:
            if invitations is None or user_id not in by_id:
                return None
            return invitation_status(latest.get(user_id), now)

        items = [
            self._to_item(user, by_id.get(str(user["id"])), invitation_of(str(user["id"]))) for user in users
        ]
        items.sort(key=lambda item: (ROLE_ORDER.get(item.role or "", 9), item.real_name or "", item.email))
        return MemberList(items=items, total_count=len(items))

    async def create_member(self, actor_id: str, data: MemberCreate) -> MemberActionResult:
        """새 계정을 만들고 지정 회원으로 등록합니다. 같은 이메일의 계정이 있으면 만들지 않습니다."""
        email = data.email.strip().lower()
        self._clean_name(data.real_name)
        self._check_password(data.password)
        users = await self.repository.find_users()
        if any(str(user.get("email") or "").lower() == email for user in users):
            self._raise_rule(MemberRuleError("email_exists"))
        try:
            user_id = await self.repository.insert_user(email, data.password)
        except MemberRuleError as error:
            self._raise_rule(error)
        # 등록에 실패해도 프로필이 없는 계정은 로그인할 수 없고, 목록에서 '미등록'으로 보여 다시 등록할 수 있습니다.
        await self._register(actor_id, user_id, email, data, temporary_password=True, attached_existing=False)
        return MemberActionResult(user_id=user_id, ok=True)

    async def register_member(self, actor_id: str, user_id: str, data: MemberRegister) -> MemberActionResult:
        """이미 있는 계정을 지정 회원으로 등록합니다. 계정과 비밀번호는 바꾸지 않습니다."""
        users = await self.repository.find_users()
        user = next((row for row in users if str(row["id"]) == user_id), None)
        if not user or not user.get("email"):
            raise HTTPException(404, "계정을 찾을 수 없습니다.")
        await self._register(
            actor_id, user_id, str(user["email"]), data, temporary_password=False, attached_existing=True
        )
        return MemberActionResult(user_id=user_id, ok=True)

    async def _register(
        self, actor_id: str, user_id: str, email: str, data: MemberRegister, *,
        temporary_password: bool, attached_existing: bool,
    ) -> None:
        display_name = self.display_name(email)
        await self._call_rule(
            "member_register",
            {
                "actor": actor_id,
                "target": user_id,
                "new_role": data.role,
                "new_real_name": self._clean_name(data.real_name),
                "new_display_name": display_name,
                "new_team_name": (data.team_name or "").strip() or None,
                "new_character_key": CHARACTERS.get(display_name.lower()),
                "temporary_password": temporary_password,
                "attached_existing": attached_existing,
            },
        )

    async def update_role(self, actor_id: str, user_id: str, role: AssignableRole) -> MemberActionResult:
        await self._call_rule(
            "member_update_access",
            {"actor": actor_id, "target": user_id, "new_role": role, "new_login_allowed": None},
        )
        return MemberActionResult(user_id=user_id, ok=True)

    async def update_login_access(self, actor_id: str, user_id: str, login_allowed: bool) -> MemberActionResult:
        await self._call_rule(
            "member_update_access",
            {"actor": actor_id, "target": user_id, "new_role": None, "new_login_allowed": login_allowed},
        )
        return MemberActionResult(user_id=user_id, ok=True)

    async def reset_password(self, actor_id: str, user_id: str, password: str) -> MemberActionResult:
        """임시 비밀번호로 재설정합니다. 대상 회원은 다음 이용 전에 새 비밀번호로 바꿔야 합니다."""
        self._check_password(password)
        params = {"actor": actor_id, "target": user_id}
        await self._call_rule("member_check_password_reset", params)
        try:
            await self.repository.update_user_password(user_id, password)
        except MemberRuleError as error:
            self._raise_rule(error)
        await self._call_rule("member_record_password_reset", params)
        return MemberActionResult(user_id=user_id, ok=True)
