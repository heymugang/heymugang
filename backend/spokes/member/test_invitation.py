import asyncio
import logging
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
import resend

# 앱 전체를 운영과 같은 import 경로(backend/ 기준)로 불러옵니다(test_member.py 와 같음).
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from spokes.member.builder.invitation_mail_builder import REPLY_GUIDE  # noqa: E402
from spokes.member.repository.invitation_mail_repository import REPLY_TO, SENDER  # noqa: E402
from main import app  # noqa: E402
from spokes.member.test_member import (  # noqa: E402, F401  (supabase 는 pytest fixture)
    EMAILS,
    ORIGIN,
    PASSWORD,
    guest,
    login,
    member_id,
    new_client,
    supabase,
)

# 초대 메일·최초 비밀번호 설정 검증. 실제 Supabase·Resend 에 접속하지 않습니다(가짜 Supabase + Resend SDK 대체).
NEW_PASSWORD = "Welcome-pass-1"
TOKEN_IN_LINK = re.compile(r"/set-password#token=([A-Za-z0-9_-]{43})")


@pytest.fixture
def mailer(monkeypatch):
    sent: list[dict] = []
    monkeypatch.setenv("RESEND_API_KEY", "test-resend-key")
    monkeypatch.delenv("PUBLIC_SITE_URL", raising=False)

    def fake_send(params):
        sent.append(params)
        return {"id": f"email-{len(sent)}"}

    monkeypatch.setattr(resend.Emails, "send", fake_send)
    monkeypatch.setattr(resend.Emails, "get", lambda email_id: {"id": email_id, "last_event": "delivered"})
    return sent


@pytest.fixture
def team(supabase):
    """운영과 같은 구성: OWNER 1·ADMIN 3·USER 14. OWNER 를 뺀 17명은 최초 비밀번호 설정 전입니다."""
    for key in [k for k, row in supabase.profiles.items() if row["role"] != "owner"]:
        supabase.profiles.pop(key)
        supabase.users.pop(key)
    for n in range(3):
        supabase.add_member(f"admin{n}@kwonsee.com", PASSWORD, "admin", must_change_password=True, real_name=f"관리자{n}")
    for n in range(14):
        supabase.add_member(f"user{n}@student.com", PASSWORD, "user", must_change_password=True, real_name=f"회원{n}")
    return supabase


def target(fake, email: str) -> str:
    return next(key for key, user in fake.users.items() if user["email"] == email)


def active(fake, email: str) -> str:
    """이미 비밀번호를 정해 정상 이용 중인 팀원 계정으로 만들고 이메일을 돌려줍니다."""
    fake.profiles[target(fake, email)]["must_change_password"] = False
    return email


ACTIVE = {"admin": "admin2@kwonsee.com", "user": "user13@student.com"}


def make_old(fake, user_id: str, seconds: int = 31) -> None:
    """발급 시각을 과거로 옮겨 30초 연속 발송 제한을 지난 상태로 만듭니다."""
    for row in fake.invitations:
        if row["user_id"] == user_id:
            row["created_at"] = (datetime.fromisoformat(row["created_at"]) - timedelta(seconds=seconds)).isoformat()


def token_of(mail: dict) -> str:
    tokens = set(TOKEN_IN_LINK.findall(mail["html"])) | set(TOKEN_IN_LINK.findall(mail["text"]))
    assert len(tokens) == 1
    return tokens.pop()


def send(owner, user_id: str):
    return owner.post(f"/admin/members/{user_id}/invitation", json={})


def complete(token: str, password: str = NEW_PASSWORD, confirmation: str | None = None, client=None):
    body = {"token": token, "new_password": password, "password_confirmation": confirmation or password}
    return (client or new_client()).post("/member-invitations/complete", json=body)


def verify(token: str, client=None):
    return (client or new_client()).post("/member-invitations/verify", json={"token": token})


def snapshot(fake) -> tuple:
    return (
        sorted((u["email"], u["password"]) for u in fake.users.values()),
        sorted((p["user_id"], p["role"], p["login_allowed"], p["must_change_password"]) for p in fake.profiles.values()),
    )


class TestExistingMembers:
    def test_team_is_listed_without_changes(self, team, mailer):
        before = snapshot(team)
        items = login(EMAILS["owner"]).get("/admin/members").json()["items"]
        roles = [item["role"] for item in items]
        assert (roles.count("owner"), roles.count("admin"), roles.count("user"), len(items)) == (1, 3, 14, 18)
        assert {item["invitation"]["status"] for item in items} == {"not_sent"}
        assert snapshot(team) == before and mailer == []

    def test_list_still_works_before_migration(self, team, mailer):
        team.missing_tables = {"member_invitations"}
        team.missing_functions = {
            "member_invitation_issue", "member_invitation_mark_delivery", "member_invitation_claim",
            "member_invitation_unclaim",
        }
        owner = login(EMAILS["owner"])
        result = owner.get("/admin/members")
        assert result.status_code == 200 and all(i["invitation"] is None for i in result.json()["items"])
        user_id = target(team, "user0@student.com")
        assert send(owner, user_id).status_code == 503
        assert mailer == [] and team.invitations == []


class TestPreview:
    @pytest.mark.parametrize(("email", "marks"), [
        ("admin0@kwonsee.com", ["HEYMUGANG OFFICE", "/email/office-team.jpg", "팀원"]),
        ("user0@student.com", ["만수", "/email/mansu-welcome.png", "#EFE8FB", "#FFF8EC"]),
    ])
    def test_role_design_without_token_or_mail(self, team, mailer, email, marks):
        before = snapshot(team)
        result = login(EMAILS["owner"]).get(f"/admin/members/{target(team, email)}/invitation/preview")
        assert result.status_code == 200
        body = result.json()
        for mark in [*marks, "내 비밀번호 설정하기", email, "https://heymugang.com/set-password#token=PREVIEW"]:
            assert mark in body["html"], mark
        assert not TOKEN_IN_LINK.search(body["html"])
        assert mailer == [] and team.invitations == [] and snapshot(team) == before

    def test_names_are_escaped(self, team, mailer):
        user_id = target(team, "user1@student.com")
        team.profiles[user_id]["real_name"] = '<img src=x onerror="alert(1)">'
        html = login(EMAILS["owner"]).get(f"/admin/members/{user_id}/invitation/preview").json()["html"]
        assert "<img src=x" not in html and "&lt;img src=x" in html


class TestSendAndComplete:
    def test_full_flow(self, team, mailer, caplog):
        caplog.set_level(logging.DEBUG)
        owner = login(EMAILS["owner"])
        email = "user2@student.com"
        user_id = target(team, email)
        others_before = {k: v["password"] for k, v in team.users.items() if k != user_id}

        result = send(owner, user_id)
        assert result.status_code == 200 and result.json()["invitation"]["status"] == "sent"
        mail = mailer[-1]
        assert mail["to"] == [email] and mail["from"] == SENDER and "만수" in mail["subject"]
        assert mail["reply_to"] == REPLY_TO == "ceo.mansu@heymugang.com"
        assert REPLY_GUIDE in mail["html"] and REPLY_GUIDE in mail["text"]
        assert "발신 전용" not in mail["html"] + mail["text"]
        token = token_of(mail)
        # 토큰 원문은 DB·응답·로그 어디에도 없고, DB 에는 해시만 있습니다.
        assert all(token not in str(row) for row in team.invitations)
        assert team.invitations[-1]["token_hash"] != token and len(team.invitations[-1]["token_hash"]) == 64
        assert token not in result.text and "token_hash" not in result.text and token not in caplog.text

        # 메일 보안 스캐너처럼 여러 번 미리 열어도 링크는 소모되지 않습니다.
        for _ in range(3):
            info = verify(token)
            assert info.status_code == 200 and info.headers["cache-control"] == "no-store"
        assert set(info.json()) == {"email", "display_name", "role", "expires_at"} and info.json()["email"] == email

        assert complete(token, NEW_PASSWORD, "Different-pass-1").status_code == 400
        assert complete(token, "short").status_code == 422
        assert verify(token).status_code == 200  # 실패한 제출은 링크를 소모하지 않습니다.
        assert complete(token).status_code == 200

        assert team.users[user_id]["password"] == NEW_PASSWORD
        assert team.profiles[user_id]["must_change_password"] is False
        assert ("password_change", user_id) in team.audit
        assert {k: v["password"] for k, v in team.users.items() if k != user_id} == others_before
        me = login(email, NEW_PASSWORD).get("/me").json()
        assert me["must_change_password"] is False and me["role"] == "user"
        assert new_client().post("/login", json={"email": email, "password": PASSWORD}).status_code == 401

        # 재사용 방지
        assert verify(token).status_code == 400 and complete(token, "Another-pass-1").status_code == 400
        assert team.users[user_id]["password"] == NEW_PASSWORD
        status = owner.get(f"/admin/members/{user_id}/invitation").json()["invitation"]
        assert status["status"] == "used" and status["used_at"]
        assert NEW_PASSWORD not in caplog.text and token not in caplog.text
        # 비밀번호를 정한 회원에게는 다시 초대할 수 없습니다.
        assert send(owner, user_id).status_code == 409

    def test_admin_mail_and_office_access(self, team, mailer):
        owner, email = login(EMAILS["owner"]), "admin1@kwonsee.com"
        assert send(owner, target(team, email)).status_code == 200
        assert "HEYMUGANG OFFICE" in mailer[-1]["subject"]
        assert complete(token_of(mailer[-1])).status_code == 200
        client = login(email, NEW_PASSWORD)
        assert client.get("/admin/stats").status_code == 200
        assert client.get("/admin/members").status_code == 403

    def test_resend_invalidates_previous_link(self, team, mailer):
        owner, user_id = login(EMAILS["owner"]), target(team, "user3@student.com")
        assert send(owner, user_id).status_code == 200
        first = token_of(mailer[-1])
        # 30초 안의 연속 발송은 막습니다(동시 클릭 대비). 메일도 다시 나가지 않습니다.
        assert send(owner, user_id).status_code == 429 and len(mailer) == 1
        make_old(team, user_id)
        assert send(owner, user_id).status_code == 200
        second = token_of(mailer[-1])
        assert first != second
        active = [r for r in team.invitations if r["user_id"] == user_id and not r["used_at"] and not r["revoked_at"]]
        assert len(active) == 1
        assert verify(first).status_code == 400 and complete(first).status_code == 400
        assert team.users[user_id]["password"] == PASSWORD
        assert complete(second).status_code == 200

    def test_expired_link(self, team, mailer):
        owner, user_id = login(EMAILS["owner"]), target(team, "user4@student.com")
        send(owner, user_id)
        token = token_of(mailer[-1])
        team.invitations[-1]["expires_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        assert verify(token).status_code == 400 and complete(token).status_code == 400
        assert owner.get(f"/admin/members/{user_id}/invitation").json()["invitation"]["status"] == "expired"
        assert team.users[user_id]["password"] == PASSWORD

    @pytest.mark.parametrize("token", [secrets.token_urlsafe(32), "PREVIEW", "a" * 43 + "'", "../" * 14 + "a"])
    def test_forged_or_malformed_token(self, team, mailer, token):
        send(login(EMAILS["owner"]), target(team, "user5@student.com"))
        before = snapshot(team)
        first, second = verify(token), complete(token)
        assert first.status_code == second.status_code == 400
        assert first.json() == second.json()  # 어떤 이유인지 알려 주지 않습니다.
        assert snapshot(team) == before

    def test_link_changes_only_its_own_account(self, team, mailer):
        owner = login(EMAILS["owner"])
        a, b = target(team, "user6@student.com"), target(team, "user7@student.com")
        send(owner, a)
        token_a = token_of(mailer[-1])
        other_email = active(team, ACTIVE["admin"])
        other_session = login(other_email)  # 다른 계정으로 로그인한 브라우저에서 열어도
        assert complete(token_a, client=other_session).status_code == 200
        assert team.users[a]["password"] == NEW_PASSWORD and team.users[b]["password"] == PASSWORD
        assert other_session.get("/me").json()["email"] == other_email  # 로그인한 계정은 바뀌지 않습니다.
        assert team.users[target(team, other_email)]["password"] == PASSWORD

    def test_blocked_member_link_stops_working(self, team, mailer):
        owner, user_id = login(EMAILS["owner"]), target(team, "user8@student.com")
        send(owner, user_id)
        token = token_of(mailer[-1])
        assert owner.post(f"/admin/members/{user_id}/login-access", json={"login_allowed": False}).status_code == 200
        assert verify(token).status_code == 400 and complete(token).status_code == 400
        assert send(owner, user_id).status_code == 409

    def test_weak_password_keeps_link_usable(self, team, mailer):
        send(login(EMAILS["owner"]), target(team, "user9@student.com"))
        token = token_of(mailer[-1])
        user_id = target(team, "user9@student.com")
        # 8자 이상이지만 Supabase 정책이 거부하는 비밀번호: 저장되지 않고, 같은 링크로 다시 시도할 수 있어야 합니다.
        assert complete(token, "password1234").status_code == 400
        assert team.users[user_id]["password"] == PASSWORD and team.profiles[user_id]["must_change_password"] is True
        assert verify(token).status_code == 200
        assert complete(token).status_code == 200

    def test_mail_failure(self, team, mailer, monkeypatch):
        def boom(params):
            raise resend.exceptions.ResendError(code=500, error_type="application_error", message="secret", suggested_action="")

        monkeypatch.setattr(resend.Emails, "send", boom)
        owner, user_id = login(EMAILS["owner"]), target(team, "user10@student.com")
        result = send(owner, user_id)
        assert result.status_code == 502 and "secret" not in result.text
        status = owner.get(f"/admin/members/{user_id}/invitation").json()["invitation"]
        assert status["status"] == "failed"
        assert team.invitations[-1]["revoked_at"] is not None

    def test_failed_mail_can_be_retried_immediately(self, team, mailer, monkeypatch):
        owner, user_id = login(EMAILS["owner"]), target(team, "user12@student.com")
        good_send = resend.Emails.send
        monkeypatch.setattr(resend.Emails, "send", lambda params: (_ for _ in ()).throw(
            resend.exceptions.ResendError(code=500, error_type="x", message="x", suggested_action="")))
        assert send(owner, user_id).status_code == 502
        monkeypatch.setattr(resend.Emails, "send", good_send)
        assert send(owner, user_id).status_code == 200  # 실패 건은 연속 발송 제한에 걸리지 않습니다.
        assert complete(token_of(mailer[-1])).status_code == 200

    def test_concurrent_submissions_use_link_once(self, team, mailer):
        """같은 링크로 동시에 여러 번 제출해도 한 번만 성공하고 비밀번호는 그 한 번의 값입니다."""
        user_id = target(team, "user0@student.com")
        send(login(EMAILS["owner"]), user_id)
        token = token_of(mailer[-1])
        passwords = [f"Parallel-pass-{n}" for n in range(8)]

        async def run():
            transport = httpx.ASGITransport(app=app)
            async with httpx._client.AsyncClient(transport=transport, base_url="http://test", headers=ORIGIN) as client:
                return await asyncio.gather(*[
                    client.post("/member-invitations/complete", json={
                        "token": token, "new_password": p, "password_confirmation": p,
                    }) for p in passwords
                ])

        codes = [r.status_code for r in asyncio.run(run())]
        assert codes.count(200) == 1 and codes.count(400) == len(passwords) - 1
        winner = passwords[codes.index(200)]
        assert team.users[user_id]["password"] == winner
        assert team.profiles[user_id]["must_change_password"] is False

    def test_resend_during_open_page(self, team, mailer):
        """회원이 이전 링크로 페이지를 열어 둔 사이 재발송되면, 이전 링크 제출은 거부되고 비밀번호는 바뀌지 않습니다."""
        owner, user_id = login(EMAILS["owner"]), target(team, "user1@student.com")
        send(owner, user_id)
        old = token_of(mailer[-1])
        assert verify(old).status_code == 200  # 페이지를 열어 둠
        make_old(team, user_id)
        send(owner, user_id)
        assert complete(old).status_code == 400
        assert team.users[user_id]["password"] == PASSWORD
        assert complete(token_of(mailer[-1])).status_code == 200

    def test_password_saved_but_flag_update_failed(self, team, mailer, monkeypatch):
        """비밀번호 저장 후 최초 변경 상태 해제만 실패하면: 링크는 소모되고 새 비밀번호로 로그인되며, 변경 화면이 한 번 더 나옵니다."""
        user_id = target(team, "user2@student.com")
        send(login(EMAILS["owner"]), user_id)
        token = token_of(mailer[-1])
        original = team._rpc

        def broken(name, body):
            if name == "member_complete_password_change":
                return httpx.Response(500, json={})
            return original(name, body)

        monkeypatch.setattr(team, "_rpc", broken)
        assert complete(token).status_code == 200
        assert team.users[user_id]["password"] == NEW_PASSWORD
        assert complete(token).status_code == 400  # 재사용 불가
        assert login("user2@student.com", NEW_PASSWORD).get("/me").json()["must_change_password"] is True

    def test_auth_server_failure_keeps_link(self, team, mailer, monkeypatch):
        """비밀번호 저장 요청 자체가 실패(인증 서버 장애)하면 링크를 되돌려 같은 링크로 다시 시도할 수 있습니다."""
        user_id = target(team, "user3@student.com")
        send(login(EMAILS["owner"]), user_id)
        token = token_of(mailer[-1])
        handle = team.handle
        monkeypatch.setattr(team, "handle", lambda r: httpx.Response(500) if (
            r.method == "PUT" and "/admin/users/" in r.url.path) else handle(r))
        assert complete(token).status_code == 502
        assert team.users[user_id]["password"] == PASSWORD and team.invitations[-1]["used_at"] is None
        monkeypatch.setattr(team, "handle", handle)
        assert complete(token).status_code == 200

    def test_status_reports_delivery_event(self, team, mailer):
        owner, user_id = login(EMAILS["owner"]), target(team, "user11@student.com")
        send(owner, user_id)
        body = owner.get(f"/admin/members/{user_id}/invitation").json()
        assert body["invitation"]["delivery_event"] == "delivered"
        assert "email-" not in str(body)  # Resend 메일 ID 는 내보내지 않습니다.


class TestInvitationAccess:
    @pytest.mark.parametrize(("role", "status"), [("admin", 403), ("user", 403), ("guest", 401), ("anonymous", 401)])
    def test_only_owner_manages_invitations(self, team, mailer, role, status):
        client = {"guest": guest, "anonymous": new_client}.get(role, lambda: login(active(team, ACTIVE[role])))()
        user_id = target(team, "user12@student.com")
        base = f"/admin/members/{user_id}/invitation"
        assert client.get(base).status_code == status
        assert client.get(f"{base}/preview").status_code == status
        assert client.post(base, json={}).status_code == status
        assert mailer == [] and team.invitations == []

    def test_owner_cannot_be_invited(self, team, mailer):
        owner = login(EMAILS["owner"])
        owner_id = member_id(team, "owner")
        assert send(owner, owner_id).status_code == 403
        assert owner.get(f"/admin/members/{owner_id}/invitation/preview").status_code == 403
        assert mailer == []

    def test_public_endpoints_check_origin(self, team, mailer):
        client = new_client()
        assert client.post(
            "/member-invitations/verify", json={"token": "x" * 43}, headers={"Origin": "https://evil.test"}
        ).status_code == 403

    def test_site_url_must_be_safe(self, team, mailer, monkeypatch):
        monkeypatch.setenv("PUBLIC_SITE_URL", "http://evil.test")
        owner = login(EMAILS["owner"])
        assert send(owner, target(team, "user13@student.com")).status_code == 503
        assert mailer == []
