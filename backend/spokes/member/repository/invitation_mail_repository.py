import asyncio
import logging
import os

import resend
from fastapi import HTTPException

# 초대 메일 발송·전달 상태 조회(Resend). 발신 주소는 서버에서 고정하며 프론트엔드 입력으로 바꿀 수 없습니다.
# heymugang.com 도메인은 Resend 에서 인증되어 있어야 합니다(문의 메일 contact@heymugang.com 과 같은 도메인).
# 표시 이름에 공백·'|'·한글이 있어 따옴표로 감쌉니다(RFC 5322 quoted-string).
SENDER = '"CEO 만수 | HEYMUGANG" <ceo.mansu@heymugang.com>'
# 회원의 답장 주소. 이 주소로 온 메일은 도메인 메일 수신 설정(Cloudflare Email Routing)이 전달합니다.
REPLY_TO = "ceo.mansu@heymugang.com"

logger = logging.getLogger("uvicorn.error")


class InvitationMailRepository:
    """External API: 메일 본문(링크 포함)·API 키·원시 오류 응답은 로그와 응답에 남기지 않습니다."""

    def __init__(self):
        pass

    @staticmethod
    def ensure_configured() -> None:
        """링크를 발급하기 전에 발송 설정부터 확인합니다(설정이 없으면 링크를 만들지 않음)."""
        api_key = os.getenv("RESEND_API_KEY")
        if not api_key:
            raise HTTPException(503, "메일 발송 설정이 완료되지 않았습니다.")
        resend.api_key = api_key

    async def send(self, to: str, subject: str, html: str, text: str) -> str | None:
        """발송을 접수하면 Resend 메일 ID 를, 실패하면 None 을 돌려줍니다(호출한 쪽이 실패로 기록)."""
        self.ensure_configured()
        params: resend.Emails.SendParams = {
            "from": SENDER,
            "to": [to],
            "reply_to": REPLY_TO,
            "subject": subject,
            "html": html,
            "text": text,
        }
        # 주의: Resend 도메인 설정의 클릭 추적(Click Tracking)은 꺼 두어야 합니다. 켜져 있으면 토큰이 담긴 주소가 추적 서버를 거칩니다.
        try:
            sent = await asyncio.to_thread(resend.Emails.send, params)
        except resend.exceptions.ResendError as error:
            logger.warning("invitation mail resend error: %s code=%s", type(error).__name__, error.code)
            return None
        except Exception as error:  # 네트워크 오류 등 SDK 밖에서 나는 예외
            logger.warning("invitation mail send failed: %s", type(error).__name__)
            return None
        email_id = sent.get("id")
        logger.info("invitation mail sent: id=%s", email_id)
        return str(email_id) if email_id else None

    async def delivery_event(self, email_id: str) -> str | None:
        """Resend 의 최근 전달 이벤트(예: delivered, bounced). 확인하지 못하면 None 입니다."""
        try:
            self.ensure_configured()
            email = await asyncio.to_thread(resend.Emails.get, email_id)
        except HTTPException:
            return None
        except Exception as error:
            logger.warning("invitation mail status failed: %s", type(error).__name__)
            return None
        event = email.get("last_event") if isinstance(email, dict) else None
        return str(event)[:40] if event else None
