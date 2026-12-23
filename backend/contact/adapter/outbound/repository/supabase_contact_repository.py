import logging
import os
from typing import Any
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from ....domain.constants.contact_constants import ATTACHMENTS_TABLE
from ....use_cases.ports.output.contact_repository_port import DuplicateContactError

# 문의 데이터는 Supabase 의 RLS 가 켜진 테이블과 비공개 Storage 버킷에 저장하고,
# service_role 키를 가진 백엔드만 접근합니다. 마이그레이션: backend/migrations/20261218_contact_mailbox.sql
MESSAGES_TABLE = "contact_messages"
STORAGE_BUCKET = "contact-attachments"
TIMEOUT_SECONDS = 15
MISSING_TABLE_CODES = {"42P01", "PGRST205"}

logger = logging.getLogger("uvicorn.error")


class SupabaseContactRepository:

    def __init__(self):
        pass

    @staticmethod
    def is_configured() -> bool:
        return bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_ROLE_KEY"))

    @staticmethod
    def _base_url() -> str:
        url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        if not url or not os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
            raise HTTPException(503, "백엔드의 Supabase 환경 변수를 확인하세요.")
        return url

    @staticmethod
    def _headers(extra: dict[str, str] | None = None) -> dict[str, str]:
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        headers = {"apikey": key}
        if not key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {key}"
        if extra:
            headers.update(extra)
        return headers

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        url = f"{self._base_url()}/{path.lstrip('/')}"
        headers = self._headers(kwargs.pop("headers", None))
        try:
            with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
                return client.request(method, url, headers=headers, **kwargs)
        except httpx.RequestError as error:
            logger.warning("contact store request failed: %s", type(error).__name__)
            raise HTTPException(502, "Supabase 서버에 연결할 수 없습니다.") from None

    @staticmethod
    def _raise_for_status(result: httpx.Response, action: str) -> None:
        if result.is_success:
            return
        code = ""
        try:
            payload = result.json()
            if isinstance(payload, dict):
                code = str(payload.get("code") or "")
        except ValueError:
            pass
        # 원시 오류 응답은 프론트로 내려주지 않고 상태 코드와 오류 코드만 기록합니다.
        logger.warning("contact store %s error: status=%s code=%s", action, result.status_code, code)
        if code in MISSING_TABLE_CODES:
            raise HTTPException(503, "우편함 테이블이 준비되지 않았습니다. 마이그레이션 SQL 을 실행해 주세요.")
        raise HTTPException(502, "우편함 데이터를 처리하지 못했습니다.")

    # ---------- 문의 저장 ----------

    def insert_message(self, record: dict[str, Any]) -> str:
        result = self._request(
            "POST",
            f"rest/v1/{MESSAGES_TABLE}",
            json=record,
            headers={"Prefer": "return=representation"},
        )
        if result.status_code == 409:
            raise DuplicateContactError
        self._raise_for_status(result, "insert message")
        return str(result.json()[0]["id"])

    def update_message(self, message_id: str, fields: dict[str, Any]) -> None:
        result = self._request(
            "PATCH",
            f"rest/v1/{MESSAGES_TABLE}",
            params={"id": f"eq.{message_id}"},
            json=fields,
            headers={"Prefer": "return=minimal"},
        )
        self._raise_for_status(result, "update message")

    def upload_attachment(self, storage_path: str, content: bytes, content_type: str) -> None:
        result = self._request(
            "POST",
            f"storage/v1/object/{STORAGE_BUCKET}/{quote(storage_path)}",
            content=content,
            headers={"Content-Type": content_type, "x-upsert": "false"},
        )
        self._raise_for_status(result, "upload attachment")

    def insert_attachments(self, rows: list[dict[str, Any]]) -> None:
        result = self._request(
            "POST",
            f"rest/v1/{ATTACHMENTS_TABLE}",
            json=rows,
            headers={"Prefer": "return=minimal"},
        )
        self._raise_for_status(result, "insert attachments")

    # ---------- 관리자 우편함 조회 ----------

    def list_messages(self, search_pattern: str | None, limit: int) -> list[dict[str, Any]]:
        params = {
            "select": (
                "id,sender_email,subject,message,created_at,is_read,delivery_status,"
                f"{ATTACHMENTS_TABLE}(count)"
            ),
            "order": "created_at.desc",
            "limit": str(limit),
        }
        if search_pattern:
            params["or"] = (
                f"(sender_email.ilike.{search_pattern},subject.ilike.{search_pattern},"
                f"message.ilike.{search_pattern})"
            )
        result = self._request("GET", f"rest/v1/{MESSAGES_TABLE}", params=params)
        self._raise_for_status(result, "list messages")
        return result.json()

    def count_unread(self) -> int:
        result = self._request(
            "GET",
            f"rest/v1/{MESSAGES_TABLE}",
            params={"select": "id", "is_read": "eq.false", "limit": "1"},
            headers={"Prefer": "count=exact"},
        )
        self._raise_for_status(result, "count unread")
        # Content-Range: 0-0/12  또는  */0
        total = result.headers.get("content-range", "").rsplit("/", 1)[-1]
        return int(total) if total.isdigit() else 0

    def get_message(self, message_id: str) -> dict[str, Any] | None:
        result = self._request(
            "GET",
            f"rest/v1/{MESSAGES_TABLE}",
            params={
                "id": f"eq.{message_id}",
                "select": (
                    "id,sender_email,subject,message,created_at,is_read,delivery_status,"
                    f"{ATTACHMENTS_TABLE}(id,file_name,content_type,size_bytes,created_at)"
                ),
            },
        )
        self._raise_for_status(result, "get message")
        rows = result.json()
        return rows[0] if rows else None

    def get_attachment(self, message_id: str, attachment_id: str) -> dict[str, Any] | None:
        result = self._request(
            "GET",
            f"rest/v1/{ATTACHMENTS_TABLE}",
            params={
                "id": f"eq.{attachment_id}",
                "message_id": f"eq.{message_id}",
                "select": "file_name,content_type,storage_path",
            },
        )
        self._raise_for_status(result, "get attachment")
        rows = result.json()
        return rows[0] if rows else None

    def download_attachment(self, storage_path: str) -> bytes:
        result = self._request(
            "GET", f"storage/v1/object/{STORAGE_BUCKET}/{quote(storage_path)}"
        )
        self._raise_for_status(result, "download attachment")
        return result.content
