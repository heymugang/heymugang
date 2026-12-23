import hashlib
import logging
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, NoReturn

from fastapi import HTTPException

from ..builder.invitation_mail_builder import InvitationMail, InvitationMailBuilder
from ..model.member_model import (
    INVITATION_TOKEN_PATTERN,
    PASSWORD_MAX_LENGTH,
    InvitationComplete,
    InvitationCompleteResult,
    InvitationInfo,
    InvitationPreview,
    InvitationSendResult,
)
from ..repository.invitation_mail_repository import InvitationMailRepository
from ..repository.member_repository import MemberRepository, MemberRuleError
from .member_service import RULE_ERRORS, invitation_status, parse_time

logger = logging.getLogger("uvicorn.error")

# 링크 유효 기간: 72시간(DB 함수가 10분~7일 범위로 한 번 더 제한)
INVITATION_VALID_SECONDS = 72 * 60 * 60
# 메일 속 링크·이미지의 사이트 주소. 운영 기본값은 heymugang.com, 테스트 환경에서는 PUBLIC_SITE_URL 로 바꿉니다.
SITE_URL_ENV = "PUBLIC_SITE_URL"
DEFAULT_SITE_URL = "https://heymugang.com"
LOCAL_SITE_PATTERN = re.compile(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$")
SET_PASSWORD_PATH = "/set-password"
# 미리보기 링크: 토큰 형식이 아니라 눌러도 동작하지 않습니다.
PREVIEW_TOKEN = "PREVIEW"
TOKEN_PATTERN = re.compile(INVITATION_TOKEN_PATTERN)
KST = timezone(timedelta(hours=9))
WEEKDAYS = "월화수목금토일"
# 링크가 잘못됐거나, 만료·사용·무효화됐거나, 계정 상태가 바뀐 경우 모두 같은 문구로 답합니다(어느 경우인지 알려 주지 않음).
INVALID_LINK_MESSAGE = "링크가 만료되었거나 이미 사용되었습니다. 최고관리자에게 새 초대 메일을 요청해 주세요."


class InvitationService:
    """Use case: 회원 초대 메일 미리보기·발송·재발송·상태 확인(최고관리자)과 최초 비밀번호 설정(링크를 받은 회원).

    - 링크 토큰은 256비트 난수이며 메일 본문에만 담깁니다. DB 에는 SHA-256 해시만 저장하고, 응답·로그에 남기지 않습니다.
    - 새로 발급하면 이전 링크는 DB 함수가 무효화합니다. 사용 처리도 DB 함수가 한 번만 허용합니다.
    - 링크 확인(verify)은 아무것도 바꾸지 않습니다. 메일 보안 스캐너가 링크를 미리 열어도 링크가 소모되지 않습니다.
    """

    def __init__(
        self,
        repository: MemberRepository | None = None,
        mail_repository: InvitationMailRepository | None = None,
        builder: InvitationMailBuilder | None = None,
    ):
        self.repository = repository or MemberRepository()
        self.mail_repository = mail_repository or InvitationMailRepository()
        self.builder = builder or InvitationMailBuilder()

    # ---------- 공통 ----------

    @staticmethod
    def site_url() -> str:
        value = os.getenv(SITE_URL_ENV, "").strip().rstrip("/") or DEFAULT_SITE_URL
        # 메일 링크가 엉뚱한 곳을 가리키지 않도록 https 주소나 내 컴퓨터(테스트) 주소만 허용합니다.
        if not (value.startswith("https://") or LOCAL_SITE_PATTERN.match(value)):
            raise HTTPException(503, "초대 메일의 사이트 주소(PUBLIC_SITE_URL) 설정을 확인하세요.")
        return value

    @staticmethod
    def hash_token(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    @staticmethod
    def expires_text(value: datetime) -> str:
        local = value.astimezone(KST)
        hour = local.hour % 12 or 12
        noon = "오전" if local.hour < 12 else "오후"
        return f"{local.year}년 {local.month}월 {local.day}일({WEEKDAYS[local.weekday()]}) {noon} {hour}:{local.minute:02d}"

    @staticmethod
    def _raise_rule(error: MemberRuleError) -> NoReturn:
        status, message = RULE_ERRORS.get(error.code, (502, "초대 메일을 처리하지 못했습니다."))
        raise HTTPException(status, message) from None

    async def _call_rule(self, function_name: str, params: dict[str, Any]) -> Any:
        try:
            return await self.repository.call_rule(function_name, params)
        except MemberRuleError as error:
            self._raise_rule(error)

    async def _target(self, user_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
        """초대 대상(ADMIN·USER 회원)의 계정과 프로필. OWNER·미등록 계정은 거부합니다."""
        profile = await self.repository.find_profile(user_id)
        if not profile:
            self._raise_rule(MemberRuleError("not_found"))
        if profile.get("role") not in ("admin", "user"):
            self._raise_rule(MemberRuleError("target_is_owner"))
        user = await self.repository.find_user(user_id)
        if not user or not user.get("email"):
            raise HTTPException(404, "계정을 찾을 수 없습니다.")
        return user, profile

    def _mail(self, profile: dict[str, Any], email: str, token: str, expires_at: datetime) -> InvitationMail:
        site = self.site_url()
        return self.builder.build(
            role=str(profile["role"]),
            real_name=str(profile.get("real_name") or profile.get("display_name") or "회원"),
            email=email,
            link=f"{site}{SET_PASSWORD_PATH}#token={token}",
            expires_text=self.expires_text(expires_at),
            site_url=site,
        )

    async def _latest(self, user_id: str) -> dict[str, Any] | None:
        rows = await self.repository.find_invitations(user_id=f"eq.{user_id}", limit="1")
        if rows is None:
            self._raise_rule(MemberRuleError("not_ready"))
        return rows[0] if rows else None

    # ---------- 최고관리자: 미리보기·발송·재발송·상태 ----------

    async def preview(self, user_id: str) -> InvitationPreview:
        """실제 발송될 메일과 같은 디자인. 토큰을 만들지 않고, 링크 자리에는 동작하지 않는 예시 주소를 넣습니다."""
        user, profile = await self._target(user_id)
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=INVITATION_VALID_SECONDS)
        mail = self._mail(profile, str(user["email"]), PREVIEW_TOKEN, expires_at)
        return InvitationPreview(role=profile["role"], subject=mail.subject, html=mail.html)

    async def send(self, actor_id: str, user_id: str) -> InvitationSendResult:
        """발송과 재발송이 같습니다: 새 링크를 발급하면 이전 링크는 즉시 무효가 됩니다."""
        user, profile = await self._target(user_id)
        self.mail_repository.ensure_configured()
        self.site_url()
        token = secrets.token_urlsafe(32)
        issued = await self._call_rule(
            "member_invitation_issue",
            {"actor": actor_id, "target": user_id, "new_token_hash": self.hash_token(token),
             "valid_seconds": INVITATION_VALID_SECONDS},
        )
        expires_at = parse_time((issued or {}).get("expires_at"))
        invitation_id = (issued or {}).get("invitation_id")
        if not expires_at or not invitation_id:
            raise HTTPException(502, "초대 링크를 만들지 못했습니다.")

        mail = self._mail(profile, str(user["email"]), token, expires_at)
        email_id = await self.mail_repository.send(str(user["email"]), mail.subject, mail.html, mail.text)
        await self._call_rule(
            "member_invitation_mark_delivery",
            {"invitation": invitation_id, "delivered": email_id is not None, "email_id": email_id},
        )
        if email_id is None:
            raise HTTPException(502, "초대 메일을 보내지 못했습니다. 잠시 후 다시 시도해 주세요.")
        return await self.status(user_id)

    async def status(self, user_id: str, *, with_delivery_event: bool = False) -> InvitationSendResult:
        await self._target(user_id)
        row = await self._latest(user_id)
        invitation = invitation_status(row, datetime.now(timezone.utc))
        if with_delivery_event and row and row.get("resend_email_id"):
            event = await self.mail_repository.delivery_event(str(row["resend_email_id"]))
            invitation = invitation.model_copy(update={"delivery_event": event})
        return InvitationSendResult(user_id=user_id, invitation=invitation)

    # ---------- 링크를 받은 회원: 확인·최초 비밀번호 설정 ----------

    async def _valid_invitation(self, token: str) -> tuple[dict[str, Any], dict[str, Any]]:
        """아무것도 바꾸지 않고 링크가 지금 쓸 수 있는지만 봅니다. 쓸 수 없으면 이유와 관계없이 같은 오류입니다."""
        if not TOKEN_PATTERN.fullmatch(token):
            raise HTTPException(400, INVALID_LINK_MESSAGE)
        row = await self.repository.find_invitation_by_hash(self.hash_token(token))
        if not row or invitation_status(row, datetime.now(timezone.utc)).status != "sent":
            raise HTTPException(400, INVALID_LINK_MESSAGE)
        profile = await self.repository.find_profile(str(row["user_id"]))
        if (
            not profile or profile.get("role") not in ("admin", "user")
            or profile.get("login_allowed") is not True or profile.get("must_change_password") is not True
        ):
            raise HTTPException(400, INVALID_LINK_MESSAGE)
        return row, profile

    async def verify(self, token: str) -> InvitationInfo:
        row, profile = await self._valid_invitation(token)
        user = await self.repository.find_user(str(row["user_id"]))
        if not user or not user.get("email"):
            raise HTTPException(400, INVALID_LINK_MESSAGE)
        return InvitationInfo(
            email=str(user["email"]),
            display_name=str(profile.get("display_name") or ""),
            role=profile["role"],
            expires_at=str(row["expires_at"]),
        )

    async def complete(self, data: InvitationComplete) -> InvitationCompleteResult:
        """링크 사용 처리(한 번만) → 그 링크의 회원 비밀번호만 변경 → 최초 변경 상태 해제."""
        if data.new_password != data.password_confirmation:
            raise HTTPException(400, "새 비밀번호와 비밀번호 확인이 서로 다릅니다.")
        if len(data.new_password.encode()) > PASSWORD_MAX_LENGTH:
            raise HTTPException(400, "비밀번호가 너무 깁니다. 더 짧은 비밀번호를 입력해 주세요.")
        if not TOKEN_PATTERN.fullmatch(data.token):
            raise HTTPException(400, INVALID_LINK_MESSAGE)
        try:
            claimed = await self.repository.call_rule("member_invitation_claim", {"token": self.hash_token(data.token)})
        except MemberRuleError:
            # 무효한 링크·DB 설정 전 모두 같은 문구(어느 경우인지 알려 주지 않음)
            raise HTTPException(400, INVALID_LINK_MESSAGE) from None
        user_id = str((claimed or {}).get("user_id") or "")
        invitation_id = (claimed or {}).get("invitation_id")
        if not user_id or not invitation_id:
            raise HTTPException(502, "비밀번호를 설정하지 못했습니다. 잠시 후 다시 시도해 주세요.")

        try:
            await self.repository.update_user_password(user_id, data.new_password)
        except (MemberRuleError, HTTPException) as error:
            # 비밀번호가 저장되지 않았으므로 같은 링크로 다시 시도할 수 있게 되돌립니다.
            await self.repository.call_rule("member_invitation_unclaim", {"invitation": invitation_id})
            if isinstance(error, MemberRuleError):
                self._raise_rule(error)
            raise
        try:
            await self.repository.call_rule("member_complete_password_change", {"target": user_id})
        except (MemberRuleError, HTTPException):
            # 비밀번호는 이미 바뀌었습니다. 이 경우 다음 로그인 때 비밀번호 변경 화면이 한 번 더 나옵니다.
            logger.warning("invitation: password set but first-change flag was not cleared")
        logger.info("invitation completed")
        return InvitationCompleteResult(ok=True)
