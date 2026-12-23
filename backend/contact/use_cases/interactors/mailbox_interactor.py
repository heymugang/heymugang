import base64
import re
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException

from ..dtos.contact_dto import MailboxAttachment, MailboxAttachmentFile, MailboxList, MailboxListItem, MailboxMessage, MailboxReadResult, MailboxUnreadCount
from ...domain.constants.contact_constants import ATTACHMENTS_TABLE, MAX_SEARCH_LENGTH
from ..ports.output.contact_repository_port import ContactRepositoryPort

LIST_LIMIT = 200
PREVIEW_LENGTH = 120
# PostgREST 필터 문법(쉼표·괄호·따옴표 등)에 쓰이는 글자를 막기 위해 검색어는 한글·영문·숫자·@._- 만 남깁니다.
SEARCH_UNSAFE = re.compile(r"[^0-9A-Za-z가-힣@._\-]+")
NOT_FOUND_DETAIL = "문의를 찾을 수 없습니다."


class MailboxInteractor:
    """관리자 우편함 Use case: 저장된 문의를 조회·가공하고, DB 원본 키를 API 응답 키로 매핑합니다."""

    def __init__(self, repository: ContactRepositoryPort):
        self.repository = repository

    def list_messages(self, query: str | None) -> MailboxList:
        store = self.repository
        rows = store.list_messages(self._search_pattern(query), LIST_LIMIT)
        return MailboxList(
            items=[self._to_list_item(row) for row in rows],
            unread_count=store.count_unread(),
        )

    def unread_count(self) -> MailboxUnreadCount:
        return MailboxUnreadCount(unread_count=self.repository.count_unread())

    def get_message(self, message_id: str) -> MailboxMessage:
        row = self.repository.get_message(message_id)
        if not row:
            raise HTTPException(404, NOT_FOUND_DETAIL)
        attachments = sorted(row.get(ATTACHMENTS_TABLE) or [], key=lambda item: str(item.get("created_at") or ""))
        return MailboxMessage(
            id=str(row["id"]),
            sender_email=row["sender_email"],
            subject=row["subject"],
            message=row["message"],
            received_at=row["created_at"],
            is_read=bool(row["is_read"]),
            delivery_status=row["delivery_status"],
            attachments=[
                MailboxAttachment(
                    id=str(item["id"]),
                    file_name=item["file_name"],
                    content_type=item["content_type"],
                    size_bytes=int(item["size_bytes"]),
                )
                for item in attachments
            ],
        )

    def set_read(self, message_id: str, is_read: bool) -> MailboxReadResult:
        store = self.repository
        if not store.get_message(message_id):
            raise HTTPException(404, NOT_FOUND_DETAIL)
        store.update_message(message_id, {
            "is_read": is_read,
            "read_at": datetime.now(timezone.utc).isoformat() if is_read else None,
        })
        return MailboxReadResult(id=message_id, is_read=is_read, unread_count=store.count_unread())

    def get_attachment(self, message_id: str, attachment_id: str) -> MailboxAttachmentFile:
        store = self.repository
        row = store.get_attachment(message_id, attachment_id)
        if not row:
            raise HTTPException(404, "첨부파일을 찾을 수 없습니다.")
        content = store.download_attachment(row["storage_path"])
        return MailboxAttachmentFile(
            file_name=row["file_name"],
            content_type=row["content_type"],
            content_base64=base64.b64encode(content).decode("ascii"),
        )

    @staticmethod
    def _search_pattern(query: str | None) -> str | None:
        if not query:
            return None
        cleaned = SEARCH_UNSAFE.sub("*", query.strip()[:MAX_SEARCH_LENGTH]).strip("*")
        return f"*{cleaned}*" if cleaned else None

    @staticmethod
    def _to_list_item(row: dict[str, Any]) -> MailboxListItem:
        message = " ".join(str(row.get("message") or "").split())
        counts = row.get(ATTACHMENTS_TABLE) or [{"count": 0}]
        return MailboxListItem(
            id=str(row["id"]),
            sender_email=row["sender_email"],
            subject=row["subject"],
            preview=message[:PREVIEW_LENGTH] + ("…" if len(message) > PREVIEW_LENGTH else ""),
            received_at=row["created_at"],
            is_read=bool(row["is_read"]),
            delivery_status=row["delivery_status"],
            attachment_count=int(counts[0].get("count", 0)) if counts else 0,
        )
