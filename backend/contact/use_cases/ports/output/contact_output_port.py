from typing import Protocol

from ....domain.vos.validated_attachment import ValidatedAttachment


class ContactOutputPort(Protocol):
    """Output port: 문의 메일 발송. 구현은 adapter/outbound/external/resend_mail_sender.py 입니다.

    발송에 실패하면 HTTPException 을 던지고, 성공하면 발송 서비스의 메일 ID(없으면 None)를 돌려줍니다.
    """

    def deliver(self, reply_to: str, subject: str, message: str, attachments: list[ValidatedAttachment]) -> str | None: ...
