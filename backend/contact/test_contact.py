import base64
import uuid
from typing import Any

import pytest
import resend
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.contact.adapter.inbound.api.v1.router.contact_router import router as contact_router
from backend.contact.adapter.inbound.api.v1.router.mailbox_router import router as mailbox_router
from backend.contact.adapter.inbound.api.v1.router import contact_router as contact_api, mailbox_router as mailbox_api
from backend.contact.use_cases.interactors import contact_interactor, mailbox_interactor
from backend.contact.domain.constants.contact_constants import ATTACHMENTS_TABLE
from backend.contact.use_cases.ports.output.contact_repository_port import DuplicateContactError

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
PDF = b"%PDF-1.4 test"
SENT: list[dict[str, Any]] = []


def b64(content: bytes) -> str:
    return base64.b64encode(content).decode()


class FakeStore:
    """Supabase 대신 메모리에 저장하는 테스트용 저장소(실제 DB·Storage 에 접근하지 않습니다)."""

    messages: dict[str, dict[str, Any]] = {}
    attachments: dict[str, dict[str, Any]] = {}
    objects: dict[str, bytes] = {}
    configured = True
    fail_insert = False

    def __init__(self):
        pass

    def is_configured(self) -> bool:
        return FakeStore.configured

    def insert_message(self, record: dict[str, Any]) -> str:
        if FakeStore.fail_insert:
            from fastapi import HTTPException
            raise HTTPException(502, "store down")
        if any(row["dedupe_key"] == record["dedupe_key"] for row in FakeStore.messages.values()):
            raise DuplicateContactError
        message_id = str(uuid.uuid4())
        FakeStore.messages[message_id] = {
            **record,
            "id": message_id,
            "is_read": False,
            "resend_email_id": None,
            "created_at": f"2026-12-18T0{len(FakeStore.messages)}:00:00+00:00",
        }
        return message_id

    def update_message(self, message_id: str, fields: dict[str, Any]) -> None:
        FakeStore.messages[message_id].update(fields)

    def upload_attachment(self, storage_path: str, content: bytes, content_type: str) -> None:
        FakeStore.objects[storage_path] = content

    def insert_attachments(self, rows: list[dict[str, Any]]) -> None:
        for row in rows:
            attachment_id = str(uuid.uuid4())
            FakeStore.attachments[attachment_id] = {**row, "id": attachment_id, "created_at": "2026-12-18"}

    def _with_attachments(self, row: dict[str, Any], count_only: bool) -> dict[str, Any]:
        items = [a for a in FakeStore.attachments.values() if a["message_id"] == row["id"]]
        return {**row, ATTACHMENTS_TABLE: [{"count": len(items)}] if count_only else items}

    def list_messages(self, search_pattern: str | None, limit: int) -> list[dict[str, Any]]:
        rows = sorted(FakeStore.messages.values(), key=lambda row: row["created_at"], reverse=True)
        if search_pattern:
            needle = search_pattern.strip("*").lower()
            rows = [r for r in rows if needle in (r["sender_email"] + r["subject"] + r["message"]).lower()]
        return [self._with_attachments(row, True) for row in rows[:limit]]

    def count_unread(self) -> int:
        return sum(1 for row in FakeStore.messages.values() if not row["is_read"])

    def get_message(self, message_id: str) -> dict[str, Any] | None:
        row = FakeStore.messages.get(message_id)
        return self._with_attachments(row, False) if row else None

    def get_attachment(self, message_id: str, attachment_id: str) -> dict[str, Any] | None:
        row = FakeStore.attachments.get(attachment_id)
        return row if row and row["message_id"] == message_id else None

    def download_attachment(self, storage_path: str) -> bytes:
        return FakeStore.objects[storage_path]


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch):
    FakeStore.messages, FakeStore.attachments, FakeStore.objects = {}, {}, {}
    FakeStore.configured, FakeStore.fail_insert = True, False
    for history in (contact_interactor._ip_history, contact_interactor._email_history, contact_interactor._message_history):
        history.clear()
    monkeypatch.setattr(contact_api, "SupabaseContactRepository", FakeStore)
    monkeypatch.setattr(mailbox_api, "SupabaseContactRepository", FakeStore)
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    SENT.clear()
    monkeypatch.setattr(resend.Emails, "send", lambda params: SENT.append(params) or {"id": "email-1"})

    # 관리자 인증(require_admin)은 Hub 등록 시 Facade 가 거는 의존성이라 여기서는 라우터만 붙여 Interactor 동작을 확인합니다.
    app = FastAPI()
    app.include_router(contact_router)
    app.include_router(mailbox_router)
    return TestClient(app)


def post_contact(client: TestClient, ip: str = "1.1.1.1", **overrides: Any):
    body = {"reply_to_email": "user@example.com", "message": "안녕하세요 문의드립니다.", **overrides}
    return client.post("/contact", json=body, headers={"x-forwarded-for": ip})


def test_send_saves_message_with_attachments_and_marks_sent(client: TestClient):
    response = post_contact(client, attachments=[
        {"file_name": "../사진.png", "content_base64": b64(PNG)},
        {"file_name": "doc.pdf", "content_base64": b64(PDF)},
    ])
    assert response.status_code == 200 and response.json() == {"sent": True}

    params = SENT[0]
    assert params["to"] == ["ceo.mansu@heymugang.com"]
    assert params["reply_to"] == "user@example.com"
    assert [a["filename"] for a in params["attachments"]] == ["사진.png", "doc.pdf"]

    (row,) = FakeStore.messages.values()
    assert row["delivery_status"] == "sent" and row["resend_email_id"] == "email-1"
    assert sorted(a["file_name"] for a in FakeStore.attachments.values()) == ["doc.pdf", "사진.png"]
    assert all(path.split("/")[1] == row["id"] for path in FakeStore.objects)


def test_duplicate_in_db_is_rejected_without_second_send(client: TestClient):
    assert post_contact(client).status_code == 200
    contact_interactor._message_history.clear()  # 다른 서버 인스턴스에서 온 요청처럼 메모리 기록을 비웁니다.
    response = post_contact(client, ip="2.2.2.2")
    assert response.status_code == 429
    assert len(SENT) == 1
    assert len(FakeStore.messages) == 1


def test_failed_send_is_recorded_and_can_be_retried(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    def boom(params: Any):
        raise resend.exceptions.ResendError(code=500, error_type="application_error", message="secret", suggested_action="")

    monkeypatch.setattr(resend.Emails, "send", boom)
    response = post_contact(client)
    assert response.status_code == 502 and "secret" not in response.text
    (row,) = FakeStore.messages.values()
    assert row["delivery_status"] == "failed"

    monkeypatch.setattr(resend.Emails, "send", lambda params: {"id": "email-2"})
    assert post_contact(client, ip="3.3.3.3").status_code == 200
    assert sorted(r["delivery_status"] for r in FakeStore.messages.values()) == ["failed", "sent"]


def test_store_outage_does_not_block_mail(client: TestClient):
    FakeStore.fail_insert = True
    assert post_contact(client).status_code == 200
    assert len(SENT) == 1 and not FakeStore.messages


def test_honeypot_neither_sends_nor_saves(client: TestClient):
    assert post_contact(client, website="http://spam").status_code == 200
    assert not SENT and not FakeStore.messages


@pytest.mark.parametrize(
    ("overrides", "status"),
    [
        ({"reply_to_email": "a@b.com\nBcc: x@y.com"}, 400),
        ({"message": " hi "}, 400),
        ({"attachments": [{"file_name": "a.png", "content_base64": b64(b"not png")}]}, 400),
        ({"attachments": [{"file_name": "a.exe", "content_base64": b64(b"MZ")}]}, 400),
        ({"attachments": [{"file_name": "a.png", "content_base64": b64(PNG)}] * 4}, 422),
    ],
)
def test_invalid_input_is_rejected_before_saving(client: TestClient, overrides: dict[str, Any], status: int):
    assert post_contact(client, **overrides).status_code == status
    assert not FakeStore.messages


def test_mailbox_list_search_read_and_attachment_download(client: TestClient):
    post_contact(client, message="첫 번째 문의입니다", attachments=[{"file_name": "doc.pdf", "content_base64": b64(PDF)}])
    post_contact(client, ip="4.4.4.4", reply_to_email="other@example.com", message="두 번째 협업 제안")

    listing = client.get("/admin/mailbox").json()
    assert listing["unread_count"] == 2
    assert [item["sender_email"] for item in listing["items"]] == ["other@example.com", "user@example.com"]
    assert listing["items"][1]["attachment_count"] == 1

    assert [i["sender_email"] for i in client.get("/admin/mailbox", params={"query": "협업"}).json()["items"]] == [
        "other@example.com"
    ]
    assert client.get("/admin/mailbox", params={"query": "),or=(id.neq.0"}).status_code == 200

    message_id = listing["items"][1]["id"]
    detail = client.get(f"/admin/mailbox/{message_id}").json()
    assert detail["message"] == "첫 번째 문의입니다"
    assert detail["attachments"][0]["file_name"] == "doc.pdf"

    read = client.post(f"/admin/mailbox/{message_id}/read", json={"is_read": True}).json()
    assert read == {"id": message_id, "is_read": True, "unread_count": 1}
    assert client.get("/admin/mailbox/unread-count").json() == {"unread_count": 1}
    unread = client.post(f"/admin/mailbox/{message_id}/read", json={"is_read": False}).json()
    assert unread["unread_count"] == 2

    attachment_id = detail["attachments"][0]["id"]
    file = client.get(f"/admin/mailbox/{message_id}/attachments/{attachment_id}").json()
    assert base64.b64decode(file["content_base64"]) == PDF
    assert file["content_type"] == "application/pdf"

    other_id = listing["items"][0]["id"]
    assert client.get(f"/admin/mailbox/{other_id}/attachments/{attachment_id}").status_code == 404
    assert client.get(f"/admin/mailbox/{uuid.uuid4()}").status_code == 404
    assert client.get("/admin/mailbox/not-a-uuid").status_code == 422


def test_search_pattern_strips_filter_syntax():
    pattern = mailbox_interactor.MailboxInteractor._search_pattern("a,b(c)*\"d\" e")
    assert pattern == "*a*b*c*d*e*"
    assert mailbox_interactor.MailboxInteractor._search_pattern("  ,,() ") is None
