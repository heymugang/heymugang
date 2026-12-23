import base64
import binascii
import hashlib
import logging
import os
import re
import threading
import time
import uuid
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import resend
from fastapi import HTTPException

from ..model.contact_model import (
    MAX_TOTAL_ATTACHMENT_BYTES,
    MIN_MESSAGE_LENGTH,
    ContactAttachment,
    ContactRequest,
    ContactResult,
)
from .contact_store_service import ContactStoreService, DuplicateContactError

# 발신·수신 주소는 서버에서 고정합니다. 프론트엔드 입력으로 바꿀 수 없습니다.
SENDER = "헤이무강 문의 <contact@heymugang.com>"
RECIPIENT = "ceo.mansu@heymugang.com"
SUBJECT_PREFIX = "[헤이무강 문의]"

EMAIL_PATTERN = re.compile(
    r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}"
)
# 줄바꿈·탭을 뺀 제어문자는 본문에서 제거합니다.
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
URL_PATTERN = re.compile(r"https?://|www\.", re.IGNORECASE)
MAX_URLS_IN_MESSAGE = 5
# 경로 구분자·제어문자 등을 제거하고 한글·영문·숫자·공백·._- 만 남깁니다.
UNSAFE_FILE_CHARS = re.compile(r"[^\w가-힣 .\-()]")

# 허용 확장자별 파일 시그니처(매직 바이트). None 이면 텍스트 파일로 검사합니다.
ZIP_SIGNATURE = (b"PK\x03\x04",)
OLE_SIGNATURE = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",)
FILE_SIGNATURES: dict[str, tuple[bytes, ...] | None] = {
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".gif": (b"GIF87a", b"GIF89a"),
    ".webp": (b"RIFF",),
    ".pdf": (b"%PDF-",),
    ".docx": ZIP_SIGNATURE,
    ".xlsx": ZIP_SIGNATURE,
    ".pptx": ZIP_SIGNATURE,
    ".hwpx": ZIP_SIGNATURE,
    ".doc": OLE_SIGNATURE,
    ".xls": OLE_SIGNATURE,
    ".ppt": OLE_SIGNATURE,
    ".hwp": OLE_SIGNATURE,
    ".txt": None,
    ".csv": None,
}
CONTENT_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".hwpx": "application/hwp+zip",
    ".doc": "application/msword",
    ".xls": "application/vnd.ms-excel",
    ".ppt": "application/vnd.ms-powerpoint",
    ".hwp": "application/x-hwp",
    ".txt": "text/plain",
    ".csv": "text/csv",
}
TEXT_ENCODINGS = ("utf-8-sig", "cp949")

# 반복 발송 방지(서버 인스턴스 메모리 기준)
IP_COOLDOWN_SECONDS = 60
HOURLY_LIMIT = 5
DUPLICATE_WINDOW_SECONDS = 10 * 60
HOUR_SECONDS = 60 * 60
DUPLICATE_DETAIL = "같은 내용의 문의가 이미 접수되었습니다."

_lock = threading.Lock()
_ip_history: dict[str, deque[float]] = {}
_email_history: dict[str, deque[float]] = {}
_message_history: dict[str, float] = {}

logger = logging.getLogger("uvicorn.error")


@dataclass
class ValidatedAttachment:
    file_name: str
    content: bytes
    content_base64: str
    content_type: str


class ContactService:

    def __init__(self):
        pass

    def send(self, data: ContactRequest, headers: Mapping[str, str], client_host: str) -> ContactResult:
        # 숨김 입력란이 채워졌으면 봇으로 보고, 봇이 재시도하지 않도록 성공처럼 응답하되 메일은 보내지 않습니다.
        if data.website.strip():
            logger.info("contact mail dropped: honeypot")
            return ContactResult(sent=True)

        reply_to = self._validate_email(data.reply_to_email)
        message = self._validate_message(data.message)
        attachments = self._validate_attachments(data.attachments)
        subject = f"{SUBJECT_PREFIX} {reply_to}"

        message_key = self._check_rate_limit(self._client_ip(headers, client_host), reply_to, message)
        dedupe_key = self._dedupe_key(reply_to, message, attachments)
        message_id = self._save(reply_to, subject, message, attachments, dedupe_key)
        try:
            email_id = self._deliver(reply_to, subject, message, attachments)
        except HTTPException:
            # 발송에 실패하면 같은 내용으로 다시 보낼 수 있도록 중복 키를 풀어 줍니다(문의 기록은 실패 상태로 남깁니다).
            with _lock:
                _message_history.pop(message_key, None)
            self._mark_delivery(message_id, {
                "delivery_status": "failed",
                "dedupe_key": f"{dedupe_key}:failed:{uuid.uuid4().hex}",
            })
            raise
        self._mark_delivery(message_id, {"delivery_status": "sent", "resend_email_id": email_id})
        return ContactResult(sent=True)

    @staticmethod
    def _validate_email(raw: str) -> str:
        email = raw.strip()
        if not EMAIL_PATTERN.fullmatch(email) or ".." in email:
            raise HTTPException(400, "회신받을 이메일 주소를 정확히 입력해 주세요.")
        return email

    @staticmethod
    def _validate_message(raw: str) -> str:
        message = CONTROL_CHARS.sub("", raw).strip()
        if len(message) < MIN_MESSAGE_LENGTH:
            raise HTTPException(400, f"메일 내용을 {MIN_MESSAGE_LENGTH}자 이상 입력해 주세요.")
        if len(URL_PATTERN.findall(message)) > MAX_URLS_IN_MESSAGE:
            raise HTTPException(400, "링크가 너무 많아 스팸으로 분류되었습니다.")
        return message

    def _validate_attachments(self, attachments: list[ContactAttachment]) -> list[ValidatedAttachment]:
        total = 0
        result: list[ValidatedAttachment] = []
        for attachment in attachments:
            file_name = self._safe_file_name(attachment.file_name)
            try:
                content = base64.b64decode(attachment.content_base64, validate=True)
            except (binascii.Error, ValueError):
                raise HTTPException(400, f"{file_name} 파일 내용을 읽을 수 없습니다.") from None
            if not content:
                raise HTTPException(400, f"{file_name} 은(는) 빈 파일입니다.")
            total += len(content)
            if total > MAX_TOTAL_ATTACHMENT_BYTES:
                raise HTTPException(
                    413, f"첨부파일은 합계 {MAX_TOTAL_ATTACHMENT_BYTES // (1024 * 1024)}MB 이하만 보낼 수 있습니다."
                )
            self._check_signature(file_name, content)
            result.append(ValidatedAttachment(
                file_name=file_name,
                content=content,
                content_base64=attachment.content_base64,
                content_type=CONTENT_TYPES[Path(file_name).suffix.lower()],
            ))
        return result

    @staticmethod
    def _safe_file_name(raw: str) -> str:
        name = UNSAFE_FILE_CHARS.sub("_", Path(raw.replace("\\", "/")).name).strip(" .")
        if Path(name).suffix.lower() not in FILE_SIGNATURES or not Path(name).stem:
            raise HTTPException(400, "이미지(JPG·PNG·GIF·WEBP) 또는 문서(PDF·DOC·XLS·PPT·HWP·TXT·CSV) 파일만 첨부할 수 있습니다.")
        return name

    @staticmethod
    def _check_signature(file_name: str, content: bytes) -> None:
        suffix = Path(file_name).suffix.lower()
        signatures = FILE_SIGNATURES[suffix]
        if signatures is None:
            if b"\x00" in content:
                raise HTTPException(400, f"{file_name} 은(는) 올바른 텍스트 파일이 아닙니다.")
            for encoding in TEXT_ENCODINGS:
                try:
                    content.decode(encoding)
                    return
                except UnicodeDecodeError:
                    continue
            raise HTTPException(400, f"{file_name} 의 글자 인코딩을 읽을 수 없습니다(UTF-8 또는 CP949).")
        valid = any(content.startswith(signature) for signature in signatures)
        if suffix == ".webp":
            valid = valid and content[8:12] == b"WEBP"
        if not valid:
            raise HTTPException(400, f"{file_name} 의 내용이 확장자와 일치하지 않습니다.")

    @staticmethod
    def _client_ip(headers: Mapping[str, str], client_host: str) -> str:
        # Vercel 은 X-Forwarded-For 를 실제 접속 IP 로 덮어씁니다. 그 밖의 환경에서는 꾸며 보낼 수 있어 믿지 않습니다.
        forwarded = ""
        if os.getenv("VERCEL"):
            forwarded = headers.get("x-forwarded-for", "").split(",")[0].strip() or headers.get("x-real-ip", "").strip()
        return forwarded or client_host or "unknown"

    @staticmethod
    def _check_rate_limit(ip: str, email: str, message: str) -> str:
        now = time.monotonic()
        email_key = email.lower()
        message_key = hashlib.sha256(f"{email_key}\n{message}".encode("utf-8")).hexdigest()
        with _lock:
            for history in (_ip_history, _email_history):
                for key in list(history):
                    while history[key] and now - history[key][0] > HOUR_SECONDS:
                        history[key].popleft()
                    if not history[key]:
                        del history[key]
            for key, sent_at in list(_message_history.items()):
                if now - sent_at > DUPLICATE_WINDOW_SECONDS:
                    del _message_history[key]

            ip_sent = _ip_history.get(ip, deque())
            email_sent = _email_history.get(email_key, deque())
            if message_key in _message_history:
                raise HTTPException(429, DUPLICATE_DETAIL)
            if ip_sent and now - ip_sent[-1] < IP_COOLDOWN_SECONDS:
                wait = int(IP_COOLDOWN_SECONDS - (now - ip_sent[-1])) + 1
                raise HTTPException(429, f"잠시 후 다시 보내 주세요. ({wait}초 후 가능)")
            if len(ip_sent) >= HOURLY_LIMIT or len(email_sent) >= HOURLY_LIMIT:
                raise HTTPException(429, "문의 발송 한도를 넘었습니다. 1시간 후 다시 시도해 주세요.")

            # 발송 시도 전에 기록해 실패 요청을 반복해도 한도를 우회하지 못하게 합니다.
            _ip_history.setdefault(ip, deque()).append(now)
            _email_history.setdefault(email_key, deque()).append(now)
            _message_history[message_key] = now
        return message_key

    @staticmethod
    def _dedupe_key(email: str, message: str, attachments: list[ValidatedAttachment]) -> str:
        """서버 인스턴스가 여러 개여도 DB 의 unique 제약으로 10분 안의 같은 문의를 한 번만 저장·발송합니다."""
        window = int(time.time() // DUPLICATE_WINDOW_SECONDS)
        digests = ",".join(hashlib.sha256(item.content).hexdigest() for item in attachments)
        raw = f"{email.lower()}\n{message}\n{digests}\n{window}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _save(
        self,
        reply_to: str,
        subject: str,
        message: str,
        attachments: list[ValidatedAttachment],
        dedupe_key: str,
    ) -> str | None:
        """문의를 Supabase 에 저장합니다. 저장소 장애가 메일 전달을 막지 않도록 중복 외 오류는 기록만 합니다."""
        store = ContactStoreService()
        if not store.is_configured():
            logger.warning("contact store skipped: supabase env missing")
            return None
        try:
            message_id = store.insert_message({
                "sender_email": reply_to,
                "subject": subject,
                "message": message,
                "source": "website",
                "dedupe_key": dedupe_key,
                "delivery_status": "pending",
            })
        except DuplicateContactError:
            raise HTTPException(429, DUPLICATE_DETAIL) from None
        except HTTPException as error:
            logger.warning("contact store insert skipped: status=%s", error.status_code)
            return None

        if attachments:
            rows = []
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
            for item in attachments:
                # Storage 키는 한글을 허용하지 않아 날짜/문의ID/UUID 로 만들고, 원래 이름은 DB 에 둡니다.
                path = f"{stamp}/{message_id}/{uuid.uuid4().hex}{Path(item.file_name).suffix.lower()}"
                try:
                    store.upload_attachment(path, item.content, item.content_type)
                except HTTPException as error:
                    logger.warning("contact attachment upload skipped: status=%s", error.status_code)
                    continue
                rows.append({
                    "message_id": message_id,
                    "file_name": item.file_name,
                    "content_type": item.content_type,
                    "size_bytes": len(item.content),
                    "storage_path": path,
                })
            if rows:
                try:
                    store.insert_attachments(rows)
                except HTTPException as error:
                    logger.warning("contact attachment rows skipped: status=%s", error.status_code)
        return message_id

    @staticmethod
    def _mark_delivery(message_id: str | None, fields: dict[str, str | None]) -> None:
        if not message_id:
            return
        try:
            ContactStoreService().update_message(message_id, fields)
        except HTTPException as error:
            logger.warning("contact delivery status update skipped: status=%s", error.status_code)

    @staticmethod
    def _deliver(reply_to: str, subject: str, message: str, attachments: list[ValidatedAttachment]) -> str | None:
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
