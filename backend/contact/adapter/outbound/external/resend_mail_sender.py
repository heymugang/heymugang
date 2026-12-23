import logging
import os

import resend
from fastapi import HTTPException

from ....domain.vos.validated_attachment import ValidatedAttachment

# 발신·수신 주소는 서버에서 고정합니다. 프론트엔드 입력으로 바꿀 수 없습니다.
SENDER = "헤이무강 문의 <contact@heymugang.com>"
RECIPIENT = "ceo.mansu@heymugang.com"

logger = logging.getLogger("uvicorn.error")


class ResendMailSender:
    """Outbound adapter: Resend 로 문의 메일을 보냅니다(use_cases/ports/output/contact_output_port.py 구현)."""

    def __init__(self):
        pass

    def deliver(self, reply_to: str, subject: str, message: str, attachments: list[ValidatedAttachment]) -> str | None:
        api_key = os.getenv("RESEND_API_KEY")
        if not api_key:
            raise HTTPException(503, "메일 발송 설정이 완료되지 않았습니다.")
        resend.api_key = api_key

        params: resend.Emails.SendParams = {
            "from": SENDER,
            "to": [RECIPIENT],
            "reply_to": reply_to,
            "subject": subject,
            "text": (
                "헤이무강 홈페이지에서 새 문의가 도착했습니다.\n\n"
                f"회신 주소: {reply_to}\n"
                f"첨부파일: {len(attachments)}개\n"
                "----------------------------------------\n\n"
                f"{message}\n"
            ),
        }
        if attachments:
            params["attachments"] = [
                {"filename": item.file_name, "content": item.content_base64} for item in attachments
            ]

        try:
            sent = resend.Emails.send(params)
        except resend.exceptions.ResendError as error:
            # 원시 오류 응답(키 정보 포함 가능)은 프론트로 내려주지 않고 종류와 코드만 기록합니다.
            logger.warning("contact mail resend error: %s code=%s", type(error).__name__, error.code)
            raise HTTPException(502, "메일을 보내지 못했습니다. 잠시 후 다시 시도해 주세요.") from None
        except Exception as error:  # 네트워크 오류 등 SDK 밖에서 나는 예외
            logger.warning("contact mail send failed: %s", type(error).__name__)
            raise HTTPException(502, "메일 서버에 연결할 수 없습니다.") from None
        email_id = sent.get("id")
        logger.info("contact mail sent: id=%s attachments=%d", email_id, len(attachments))
        return str(email_id) if email_id else None
