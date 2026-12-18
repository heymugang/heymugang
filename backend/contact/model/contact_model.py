from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# 첨부파일 원본 총용량 상한. base64 로 늘어나도(약 4MB) Vercel 함수 요청 본문 상한(4.5MB) 안에 들어갑니다.
MAX_TOTAL_ATTACHMENT_BYTES = 3 * 1024 * 1024
MAX_ATTACHMENT_COUNT = 3
# base64 는 원본 3바이트를 4글자로 늘리므로 원본 상한에 맞춰 길이를 제한합니다.
MAX_BASE64_LENGTH = (MAX_TOTAL_ATTACHMENT_BYTES + 2) // 3 * 4
MAX_MESSAGE_LENGTH = 5000
MIN_MESSAGE_LENGTH = 5
MAX_SEARCH_LENGTH = 100

DeliveryStatus = Literal["pending", "sent", "failed"]


class ContactModel:

    def __init__(self):
        pass


# POST /contact 요청·응답 스키마: 필드명이 frontend/components/contact-mail-dialog.tsx 의 타입과 같아야 합니다.
class ContactAttachment(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1, max_length=MAX_BASE64_LENGTH)


class ContactRequest(BaseModel):
    reply_to_email: str = Field(min_length=3, max_length=254)
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)
    attachments: list[ContactAttachment] = Field(default_factory=list, max_length=MAX_ATTACHMENT_COUNT)
    # 스팸 방지용 숨김 입력란(honeypot). 사람은 비워 두고, 자동 입력 봇만 값을 채웁니다.
    website: str = Field(default="", max_length=200)


class ContactResult(BaseModel):
    sent: bool


# /admin/mailbox 응답 스키마: 필드명이 frontend/lib/office-types.ts 의 타입, DB 컬럼(contact_messages·contact_attachments)과 같아야 합니다.
class MailboxListItem(BaseModel):
    id: str
    sender_email: str
    subject: str
    preview: str
    received_at: datetime
    is_read: bool
    delivery_status: DeliveryStatus
    attachment_count: int


class MailboxList(BaseModel):
    items: list[MailboxListItem]
    unread_count: int


class MailboxUnreadCount(BaseModel):
    unread_count: int


class MailboxAttachment(BaseModel):
    id: str
    file_name: str
    content_type: str
    size_bytes: int


class MailboxMessage(BaseModel):
    id: str
    sender_email: str
    subject: str
    message: str
    received_at: datetime
    is_read: bool
    delivery_status: DeliveryStatus
    attachments: list[MailboxAttachment]


class MailboxReadRequest(BaseModel):
    is_read: bool


class MailboxReadResult(BaseModel):
    id: str
    is_read: bool
    unread_count: int


class MailboxAttachmentFile(BaseModel):
    file_name: str
    content_type: str
    content_base64: str
