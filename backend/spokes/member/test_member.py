import asyncio
import logging
import re
import sys
import uuid
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

# 앱 전체(Main → Facade → Hub → Spoke)를 운영과 같은 import 경로로 불러와 실제 보안 의존성을 검사합니다.
BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND))

from facade.config import facade_config  # noqa: E402
from hub.spoke_registry import SpokeRegistry  # noqa: E402
from main import app  # noqa: E402
from spokes.member.fake_supabase import FakeSupabase  # noqa: E402
from spokes.member.service.member_service import MemberService  # noqa: E402

ORIGIN = {"Origin": "http://127.0.0.1:5173"}
PASSWORD = "Member-pass-1"
TEMPORARY = "Temporary-pass-1"
NEW_PASSWORD = "Changed-pass-1"
EMAILS = {"owner": "boss@heymugang.com", "admin": "one@kwonsee.com", "user": "two@student.com"}
ADMIN_READS = ["/admin/stats"]
OWNER_READS = ["/admin/activity-logs", "/admin/members", "/admin/mailbox/unread-count", "/admin/saju/requests"]


@pytest.fixture
def supabase(monkeypatch, tmp_path):
    fake = FakeSupabase()
    # 실제 backend/.env 를 읽지 않고, 모든 외부 요청을 가짜 Supabase 로 보냅니다.
    monkeypatch.setattr(facade_config, "ENV_PATH", tmp_path / "none.env")
    monkeypatch.setenv("SUPABASE_URL", "http://supabase.test")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "test-public")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-service")
    monkeypatch.setenv("ACTIVITY_HASH_SECRET", "x" * 64)
    monkeypatch.delenv("PUBLIC_SIGNUP_ENABLED", raising=False)
    # 예전 관리자 이메일 목록이 남아 있어도 권한에 영향을 주지 않아야 합니다.
    monkeypatch.setenv("ADMIN_EMAILS", EMAILS["user"])
    original = httpx.AsyncClient

    def fake_client(**kwargs):
        return original(transport=httpx.MockTransport(fake.handle), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", fake_client)
    monkeypatch.setattr(httpx, "request", lambda *a, **k: pytest.fail("외부 요청"))
    for role, email in EMAILS.items():
        fake.add_member(email, PASSWORD, role)
    return fake


def new_client() -> TestClient:
    return TestClient(app, headers=ORIGIN)


def login(email: str, password: str = PASSWORD) -> TestClient:
    client = new_client()
    result = client.post("/login", json={"email": email, "password": password})
    assert result.status_code == 200, result.text
    return client


def guest() -> TestClient:
    client = new_client()
    assert client.post("/auth/guest", json={}).status_code == 200
    return client


def member_id(fake: FakeSupabase, role: str) -> str:
    return next(key for key, row in fake.profiles.items() if row["role"] == role)


class TestLogin:
    @pytest.mark.parametrize("role", ["owner", "admin", "user"])
    def test_each_role_logs_in(self, supabase, role):
        client = new_client()
        result = client.post("/login", json={"email": EMAILS[role].upper(), "password": PASSWORD})
        assert result.status_code == 200
        body = result.json()
        assert body["role"] == role and body["is_admin"] is (role != "user")
        # 본명·토큰은 응답에 없습니다.
        assert set(body) == {"email", "display_name", "role", "is_admin", "character_key", "must_change_password"}
        assert "HttpOnly" in result.headers["set-cookie"]
        assert client.get("/me").json() == body

    def test_unregistered_account_is_rejected_like_wrong_password(self, supabase):
        supabase.add_user("outsider@gmail.com", PASSWORD)
        client = new_client()
        unregistered = client.post("/login", json={"email": "outsider@gmail.com", "password": PASSWORD})
        wrong = client.post("/login", json={"email": EMAILS["user"], "password": "wrong-pass"})
        assert unregistered.status_code == wrong.status_code == 401
        assert unregistered.json() == wrong.json()
        assert supabase.sessions == {}

    def test_signup_is_closed(self, supabase):
        before = len(supabase.users)
        result = new_client().post("/signup", json={"email": "new@gmail.com", "password": PASSWORD})
        assert result.status_code == 403 and len(supabase.users) == before

    def test_repeated_failures_are_limited(self, supabase):
        client = new_client()
        codes = [
            client.post("/login", json={"email": EMAILS["user"], "password": "wrong"}).status_code for _ in range(6)
        ]
        assert codes == [401] * 5 + [429]

    def test_https_cookie_is_secure(self, supabase):
        result = new_client().post(
            "/login", json={"email": EMAILS["user"], "password": PASSWORD}, headers={"x-forwarded-proto": "https"}
        )
        assert "Secure" in result.headers["set-cookie"]


class TestAccess:
    @pytest.mark.parametrize(
        ("role", "admin_status", "owner_status"),
        [("owner", 200, 200), ("admin", 200, 403), ("user", 403, 403), ("guest", 401, 401), ("anonymous", 401, 401)],
    )
    def test_admin_and_owner_reads(self, supabase, monkeypatch, role, admin_status, owner_status):
        from contact.service.mailbox_service import MailboxService
        from spokes.guest.persona.use_cases.interactors.persona_interactor import PersonaInteractor

        async def no_requests(self, status):
            return {"items": [], "counts": {}, "total_count": 0}

        # 우편함·사주 요청의 업무 로직은 각 Spoke 테스트가 맡고, 여기서는 권한만 봅니다.
        monkeypatch.setattr(MailboxService, "unread_count", lambda self: {"unread_count": 0})
        monkeypatch.setattr(PersonaInteractor, "list_requests", no_requests)
        client = {"guest": guest, "anonymous": new_client}.get(role, lambda: login(EMAILS[role]))()
        for path in ADMIN_READS:
            assert client.get(path).status_code == admin_status, path
        for path in OWNER_READS:
            if owner_status == 200 and path == "/admin/saju/requests":
                continue  # 응답 모델은 persona 가 정하므로 거부되는 역할만 확인합니다.
            assert client.get(path).status_code == owner_status, path

    @pytest.mark.parametrize(
        ("role", "status"), [("owner", 422), ("admin", 422), ("user", 422), ("guest", 401), ("anonymous", 401)]
    )
    def test_member_service(self, supabase, role, status):
        # 422 = 권한을 통과해 입력 검증까지 도달
        client = {"guest": guest, "anonymous": new_client}.get(role, lambda: login(EMAILS[role]))()
        assert client.post("/feature/upload", json={}).status_code == status

    def test_public_service_is_open_to_guest(self, supabase):
        assert guest().post("/chat", json={}).status_code == 422
        assert guest().get("/me").json()["role"] == "guest"

    def test_other_origin_is_rejected(self, supabase):
        client = login(EMAILS["owner"])
        assert client.get("/admin/members", headers={"Origin": "https://evil.test"}).status_code == 403

    def test_real_name_only_in_member_management(self, supabase):
        assert "본명" in login(EMAILS["owner"]).get("/admin/members").text
        admin = login(EMAILS["admin"])
        for path in ["/me", *ADMIN_READS, *OWNER_READS]:
            assert "본명" not in admin.get(path).text

    def test_role_change_and_block_apply_to_open_session(self, supabase):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        target = member_id(supabase, "admin")
        assert owner.post(f"/admin/members/{target}/role", json={"role": "user"}).status_code == 200
        assert admin.get("/admin/stats").status_code == 403
        assert owner.post(f"/admin/members/{target}/login-access", json={"login_allowed": False}).status_code == 200
        assert admin.get("/me").status_code == 401
        assert admin.post("/auth/guest", json={}).status_code == 200


class TestEscalation:
    @pytest.mark.parametrize("role", ["admin", "user"])
    def test_non_owner_cannot_manage_members(self, supabase, role):
        client = login(EMAILS[role])
        own, owner = member_id(supabase, role), member_id(supabase, "owner")
        create = {"email": "x@x.com", "password": TEMPORARY, "real_name": "이름", "role": "admin"}
        attempts = [
            ("/admin/members", create),
            (f"/admin/members/{own}/role", {"role": "admin"}),
            (f"/admin/members/{own}/register", {"real_name": "이름", "role": "admin"}),
            (f"/admin/members/{owner}/login-access", {"login_allowed": False}),
            (f"/admin/members/{owner}/password", {"password": TEMPORARY}),
        ]
        assert [client.post(path, json=body).status_code for path, body in attempts] == [403] * len(attempts)

    def test_owner_is_protected(self, supabase):
        client, owner = login(EMAILS["owner"]), member_id(supabase, "owner")
        for action, body in [
            ("role", {"role": "user"}), ("login-access", {"login_allowed": False}), ("password", {"password": TEMPORARY}),
        ]:
            assert client.post(f"/admin/members/{owner}/{action}", json=body).status_code == 403
        assert supabase.profiles[owner]["role"] == "owner"
        assert supabase.users[owner]["password"] == PASSWORD

    def test_owner_role_cannot_be_granted(self, supabase):
        client, target = login(EMAILS["owner"]), member_id(supabase, "user")
        assert client.post(f"/admin/members/{target}/role", json={"role": "owner"}).status_code == 422


class TestAccounts:
    def test_temporary_password_must_be_changed(self, supabase, caplog):
        caplog.set_level(logging.DEBUG)
        owner = login(EMAILS["owner"])
        created = owner.post("/admin/members", json={
            "email": "New@Kivikibi.com", "password": TEMPORARY, "real_name": "새 회원", "role": "admin",
        })
        assert created.status_code == 200 and TEMPORARY not in created.text

        client, other = login("new@kivikibi.com", TEMPORARY), login("new@kivikibi.com", TEMPORARY)
        me = client.get("/me").json()
        assert (me["display_name"], me["character_key"], me["must_change_password"]) == ("Kivikibi", "fennec_fox", True)
        assert client.get("/admin/stats").status_code == 403
        assert client.post("/feature/upload", json={}).status_code == 403
        assert client.post("/chat", json={"message": "안녕"}).status_code == 403

        def change(current, new):
            return client.post("/auth/password", json={"current_password": current, "new_password": new}).status_code

        assert change("wrong-pass", NEW_PASSWORD) == 400
        assert change(TEMPORARY, TEMPORARY) == 400
        assert change(TEMPORARY, "short") == 422
        assert change(TEMPORARY, NEW_PASSWORD) == 200
        assert client.get("/admin/stats").status_code == 200
        assert other.get("/me").status_code == 401
        assert new_client().post(
            "/login", json={"email": "new@kivikibi.com", "password": TEMPORARY}
        ).status_code == 401
        assert TEMPORARY not in caplog.text and NEW_PASSWORD not in caplog.text

    @pytest.mark.parametrize("role", ["owner", "admin", "user"])
    def test_each_role_changes_own_password(self, supabase, role):
        client, other = login(EMAILS[role]), login(EMAILS[role])
        body = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
        result = client.post("/auth/password", json=body)
        assert result.status_code == 200 and result.json()["role"] == role
        # 이 기기는 로그인이 유지되고, 다른 기기와 예전 비밀번호는 막힙니다.
        assert client.get("/me").status_code == 200
        assert other.get("/me").status_code == 401
        assert new_client().post("/login", json={"email": EMAILS[role], "password": PASSWORD}).status_code == 401
        login(EMAILS[role], NEW_PASSWORD)

    def test_password_change_attempts_are_limited(self, supabase):
        client = login(EMAILS["user"])
        body = {"current_password": "wrong-pass", "new_password": NEW_PASSWORD}
        assert [client.post("/auth/password", json=body).status_code for _ in range(6)] == [400] * 5 + [429]

    @pytest.mark.parametrize("role", ["owner", "admin", "user"])
    def test_temporary_password_blocks_every_member_route(self, supabase, role):
        """Hub 에 등록된 회원·관리자·최고관리자 API 전부: 임시 비밀번호 상태에서는 403 입니다(새 API 도 자동으로 검사)."""
        supabase.profiles[member_id(supabase, role)]["must_change_password"] = True
        client = login(EMAILS[role])
        checked = 0
        for entry in SpokeRegistry().entries():
            if entry.access == "public":
                continue
            for route in entry.router.routes:
                path = re.sub(r"\{[^}]+\}", str(uuid.uuid4()), route.path)
                for method in route.methods - {"HEAD"}:
                    result = client.request(method, path, json={} if method == "POST" else None)
                    assert result.status_code == 403, f"{method} {route.path}"
                    assert "임시 비밀번호" in result.json()["detail"]
                    checked += 1
        assert checked >= 15

    def test_password_change_needs_login(self, supabase):
        body = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
        assert new_client().post("/auth/password", json=body).status_code == 401
        assert guest().post("/auth/password", json=body).status_code == 401

    def test_existing_account_is_not_duplicated(self, supabase):
        owner = login(EMAILS["owner"])
        existing = supabase.add_user("old@askdamby.com", PASSWORD)
        before = len(supabase.users)
        create = {"email": "OLD@askdamby.com", "password": TEMPORARY, "real_name": "기존", "role": "admin"}
        assert owner.post("/admin/members", json=create).status_code == 409
        register = {"real_name": "기존", "role": "admin"}
        assert owner.post(f"/admin/members/{existing}/register", json=register).status_code == 200
        assert owner.post(f"/admin/members/{existing}/register", json=register).status_code == 409
        assert len(supabase.users) == before
        me = login("old@askdamby.com").get("/me").json()
        assert (me["character_key"], me["must_change_password"]) == ("cat", False)

    def test_reset_password_requires_change(self, supabase):
        owner, target = login(EMAILS["owner"]), member_id(supabase, "user")
        assert owner.post(f"/admin/members/{target}/password", json={"password": TEMPORARY}).status_code == 200
        assert login(EMAILS["user"], TEMPORARY).get("/me").json()["must_change_password"] is True

    @pytest.mark.parametrize(("email", "name"), [
        ("a@heymugang.com", "Heymugang"), ("a@KWONSEE.com", "Kwonsee"), ("a@abc.co.kr", "Abc"),
        ("a@mail.abc.com", "Abc"), ("a@abc.kr", "Abc"),
    ])
    def test_display_name(self, email, name):
        assert MemberService.display_name(email) == name


class TestLoginLimit:
    def attempt(self, client: TestClient, password: str, ip: str = "") -> int:
        headers = {"x-real-ip": ip} if ip else {}
        return client.post("/login", json={"email": EMAILS["owner"], "password": password}, headers=headers).status_code

    @pytest.mark.parametrize("missing", [set(), {"auth_login_reserve", "auth_login_release"}])
    def test_limit_works_before_and_after_migration(self, supabase, missing):
        """20261223_login_attempt_limit.sql 적용 전(기존 함수)·후 모두 5회 실패 뒤 막고, 성공하면 실패 기록을 지웁니다."""
        supabase.missing_functions = missing
        client = new_client()
        assert [self.attempt(client, "wrong") for _ in range(4)] == [401] * 4
        assert self.attempt(client, PASSWORD) == 200
        assert [self.attempt(client, "wrong") for _ in range(6)] == [401] * 5 + [429]
        assert self.attempt(client, PASSWORD) == 429

    def test_successful_logins_do_not_use_up_the_ip_limit(self, supabase):
        assert [self.attempt(new_client(), PASSWORD) for _ in range(25)] == [200] * 25
        assert supabase.failures == []

    def test_parallel_requests_cannot_exceed_the_limit(self, supabase):
        checked = []

        async def slow_handle(request):
            await asyncio.sleep(0.01)
            if request.url.path.endswith("/token"):
                checked.append(1)
            return supabase.handle(request)

        transport = httpx.ASGITransport(app=app)

        async def run():
            async with httpx._client.AsyncClient(transport=transport, base_url="http://test", headers=ORIGIN) as client:
                body = {"email": EMAILS["owner"], "password": "wrong"}
                return await asyncio.gather(*[client.post("/login", json=body) for _ in range(30)])

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(
                httpx, "AsyncClient",
                lambda **kwargs: httpx._client.AsyncClient(transport=httpx.MockTransport(slow_handle), **kwargs),
            )
            codes = [result.status_code for result in asyncio.run(run())]
        assert len(checked) == 5 and codes.count(401) == 5 and codes.count(429) == 25

    def test_auth_server_outage_is_not_counted(self, supabase, monkeypatch):
        handle = supabase.handle
        monkeypatch.setattr(
            supabase, "handle", lambda r: httpx.Response(500) if r.url.path.endswith("/token") else handle(r)
        )
        assert [self.attempt(new_client(), PASSWORD) for _ in range(6)] == [502] * 6
        assert supabase.failures == []

    def test_proxy_ip_header_is_trusted_only_on_vercel(self, supabase, monkeypatch):
        monkeypatch.delenv("VERCEL", raising=False)
        client = new_client()
        assert [self.attempt(client, "wrong", f"10.0.0.{n}") for n in range(6)] == [401] * 5 + [429]
        monkeypatch.setenv("VERCEL", "1")
        assert self.attempt(client, "wrong", "10.0.0.99") == 401


class TestInputHardening:
    @pytest.mark.parametrize("value", [b"\xe9\xff", b"a b", b'"a\\012b"', b"x" * 9000])
    def test_broken_cookie_is_treated_as_logged_out(self, supabase, value):
        headers = httpx.Headers([(b"origin", ORIGIN["Origin"].encode()), (b"cookie", b"naebiseo_access=" + value)])
        client = TestClient(app)
        assert client.get("/me", headers=headers).status_code == 401
        assert client.get("/admin/members", headers=headers).status_code == 401
        assert client.post("/visit", json={}, headers=headers).status_code == 200
        assert client.post("/logout", json={}, headers=headers).status_code == 200

    def test_validation_error_does_not_echo_input(self, supabase):
        result = new_client().post("/login", json={"email": EMAILS["user"], "password": "S" * 200})
        assert result.status_code == 422 and "SSS" not in result.text
        assert result.json()["detail"][0]["loc"] == ["body", "password"]

    def test_chat_question_length(self, supabase):
        client = guest()
        assert client.post("/chat", json={"question": "가" * 501}).status_code == 422
        assert client.post("/chat", json={"question": "  한국의   수도는\n 어디야 ?"}).json()["answer"] == "서울입니다."
