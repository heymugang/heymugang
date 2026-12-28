"""OWNER 의 Google OTP(Supabase TOTP MFA): 등록 자격, 승인된 OTP 만 인정하는지, 우회·복구·다른 역할 영향을 확인합니다."""

import base64
import hashlib
import hmac
import json
import logging
import struct
import time
import uuid

import httpx
import pytest

from facade.auth.service.owner_totp_service import OWNER_TOTP_COOKIE
from facade.config.facade_config import ACCESS_COOKIE
from hub.spoke_registry import SpokeRegistry
from spokes.member.test_member import (  # noqa: F401
    EMAILS, NEW_PASSWORD, PASSWORD, login, member_id, new_client, supabase,
)

OWNER_GETS = ["/admin/members", "/admin/activity-logs", "/admin/mailbox", "/admin/mailbox/unread-count",
              "/admin/saju/requests"]
SETUP_CODE = "local-setup-code-0123456789-abcdefghij"


def b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def otp(secret: str, offset: int = 0) -> str:
    """RFC 6238: Google Authenticator 와 같은 계산(SHA-1, 30초, 6자리)."""
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", int(time.time()) // 30 + offset), hashlib.sha1).digest()
    start = digest[-1] & 15
    return f"{(struct.unpack('>I', digest[start:start + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def wrong(secret: str) -> str:
    valid = {otp(secret, offset) for offset in (-2, -1, 0, 1, 2)}
    return next(code for code in ("000000", "111111", "222222", "333333", "444444", "555555") if code not in valid)


class FakeMfa:
    """테스트 전용: Supabase Auth(GoTrue) 의 MFA 규칙을 흉내 냅니다. 규칙은 실제 GoTrue 로 따로 확인했습니다."""

    def __init__(self, fake):
        self.fake, self.original = fake, fake.handle
        self.factors: dict[str, dict] = {}
        self.challenges: dict[str, str] = {}
        self.session_ids: dict[str, str] = {}
        self.levels: dict[str, str] = {}
        self.fail: str | None = None

    def user_factors(self, user_id: str) -> list[dict]:
        return [{k: v for k, v in row.items() if k not in ("secret", "user_id")}
                for row in self.factors.values() if row["user_id"] == user_id]

    def issue(self, user_id: str, session: str, level: str, verified_at: int | None = None) -> str:
        now = int(time.time())
        methods = [{"method": "password", "timestamp": now}]
        if level == "aal2":
            methods.insert(0, {"method": "totp", "timestamp": verified_at or now})
        claims = {"sub": user_id, "aal": level, "amr": methods, "session_id": session, "jti": uuid.uuid4().hex}
        token = f"{b64(b'{}')}.{b64(json.dumps(claims).encode())}.sig"
        self.fake.sessions[token], self.session_ids[token], self.levels[session] = user_id, session, level
        return token

    def drop_sessions(self, user_id: str, keep) -> None:
        self.fake.sessions = {t: u for t, u in self.fake.sessions.items() if u != user_id or keep(self.session_ids[t])}

    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.host != "supabase.test":
            return self.original(request)
        path, method = request.url.path.removeprefix("/auth/v1/"), request.method
        if self.fail and self.fail in f"{method} {path}":
            return httpx.Response(500, json={"msg": "raw supabase detail"})
        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        body = json.loads(request.content) if request.content else {}
        user_id = self.fake.sessions.get(token)
        level = self.levels.get(self.session_ids.get(token, ""), "aal1")
        if path.startswith("factors"):
            return self._factors(path.split("/")[1:], method, body, user_id, level, token)
        if path.startswith("admin/users/") and "/factors/" in path:
            assert request.headers["apikey"] == "test-service"
            self.factors.pop(path.rsplit("/", 1)[1])
            return httpx.Response(200, json={})
        if path.startswith("admin/users/") and method == "PUT":
            assert request.headers["apikey"] == "test-service"
            target = path.rsplit("/", 1)[1]
            if "app_metadata" in body:
                self.fake.users[target].setdefault("app_metadata", {}).update(body["app_metadata"])
                return httpx.Response(200, json={})
            self.drop_sessions(target, lambda _: False)
        verified = [row for row in self.user_factors(user_id or "") if row["status"] == "verified"]
        if path == "user" and method == "PUT" and verified and level != "aal2":
            return httpx.Response(401, json={"error_code": "insufficient_aal"})
        if path == "logout" and user_id and request.url.params.get("scope") == "others":
            self.drop_sessions(user_id, lambda session: session == self.session_ids[token])
            return httpx.Response(204)
        response = self.original(request)
        if response.is_success and path == "token":
            data = response.json()
            owner = self.fake.sessions.pop(data["access_token"])
            return httpx.Response(200, json={
                **data, "access_token": self.issue(owner, uuid.uuid4().hex, "aal1"),
                "user": {**data["user"], "factors": self.user_factors(owner)},
            })
        if response.is_success and (path == "user" or path.startswith("admin/users/")) and "id" in response.json():
            data = response.json()
            return httpx.Response(200, json={**data, "factors": self.user_factors(data["id"])})
        return response

    def _factors(self, parts, method, body, user_id, level, token) -> httpx.Response:
        if not user_id:
            return httpx.Response(403, json={"error_code": "session_not_found"})
        verified = [row for row in self.user_factors(user_id) if row["status"] == "verified"]
        if not parts:
            if verified and level != "aal2":
                return httpx.Response(403, json={"error_code": "insufficient_aal"})
            secret = base64.b32encode(uuid.uuid4().bytes + b"1234").decode()
            row = {"id": str(uuid.uuid4()), "user_id": user_id, "status": "unverified", "factor_type": "totp",
                   "friendly_name": body.get("friendly_name", ""), "secret": secret}
            self.factors[row["id"]] = row
            return httpx.Response(200, json={
                "id": row["id"], "type": "totp",
                "totp": {"qr_code": "<svg></svg>", "secret": secret, "uri": f"otpauth://totp/x?secret={secret}"},
            })
        row = self.factors.get(parts[0])
        if not row or row["user_id"] != user_id:
            return httpx.Response(404, json={"error_code": "mfa_factor_not_found"})
        if parts[1] == "challenge":
            challenge = str(uuid.uuid4())
            self.challenges[challenge] = row["id"]
            return httpx.Response(200, json={"id": challenge, "type": "totp", "expires_at": 0})
        if self.challenges.get(body["challenge_id"]) != row["id"]:
            return httpx.Response(422, json={"error_code": "mfa_factor_not_found"})
        if body["code"] not in {otp(row["secret"], offset) for offset in (-1, 0, 1)}:
            return httpx.Response(422, json={"error_code": "mfa_verification_failed", "msg": "Invalid TOTP code"})
        row["status"] = "verified"
        self.factors = {
            key: other for key, other in self.factors.items()
            if other["user_id"] != user_id or other["status"] == "verified"
        }
        session = self.session_ids[token]
        self.levels[session] = "aal2"
        self.drop_sessions(user_id, lambda other: self.levels[other] == "aal2")
        return httpx.Response(200, json={"access_token": self.issue(user_id, session, "aal2"), "expires_in": 3600})


@pytest.fixture
def mfa(supabase, monkeypatch):  # noqa: F811
    fake = FakeMfa(supabase)
    monkeypatch.setattr(supabase, "handle", fake.handle)
    monkeypatch.setenv("OWNER_ACCESS_ENABLED", "true")
    monkeypatch.setenv("OWNER_TOTP_SETUP_CODE", SETUP_CODE)
    return fake


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in ("OWNER_ACCESS_ENABLED", "OWNER_TOTP_SETUP_CODE"):
        monkeypatch.delenv(name, raising=False)


def owner_codes(client) -> list[int]:
    return [client.get(path).status_code for path in OWNER_GETS]


def post(client, action: str, **body) -> httpx.Response:
    return client.post(f"/auth/owner-totp/{action}", json=body)


def register(client, **proof) -> str:
    """OTP 를 등록하고 비밀키를 돌려줍니다."""
    result = post(client, "setup", **(proof or {"setup_code": SETUP_CODE}))
    assert result.status_code == 200, result.text
    secret = result.json()["secret"]
    result = post(client, "confirm", code=otp(secret))
    assert result.status_code == 200, result.text
    return secret


def status(client) -> dict:
    return client.get("/auth/owner-access").json()


def direct(mfa, token: str, path: str, **body) -> httpx.Response:
    """공격자가 백엔드를 거치지 않고 Supabase 를 직접 호출하는 경우."""
    return mfa.handle(httpx.Request(
        "POST", f"http://supabase.test/auth/v1/{path}", json=body, headers={"Authorization": f"Bearer {token}"}
    ))


def direct_enroll(mfa, token: str) -> str:
    """Supabase 에 직접 자기 OTP 를 등록해 받은 aal2 토큰."""
    factor = direct(mfa, token, "factors", factor_type="totp").json()
    challenge = direct(mfa, token, f"factors/{factor['id']}/challenge").json()["id"]
    return direct(
        mfa, token, f"factors/{factor['id']}/verify", challenge_id=challenge, code=otp(factor["totp"]["secret"])
    ).json()["access_token"]


# ---------- 등록과 확인 ----------


def test_register_then_verify_on_next_login(supabase, mfa):  # noqa: F811
    client = login(EMAILS["owner"])
    assert status(client) == {"required": True, "expires_in": 0, "totp_registered": False}
    assert owner_codes(client) == [403] * len(OWNER_GETS)
    assert post(client, "verify", code="123456").status_code == 409

    result = post(client, "setup", setup_code=SETUP_CODE)
    assert result.json()["qr_code"].startswith("data:image/svg+xml;base64,")
    assert result.headers["cache-control"] == "no-store"
    # QR 을 받기만 하고 번호를 확인하지 않으면 열리지 않습니다.
    assert client.get("/admin/members").status_code == 403
    result = post(client, "confirm", code=otp(result.json()["secret"]))
    assert result.json() == {"totp_registered": True} and OWNER_TOTP_COOKIE not in client.cookies
    assert client.get("/admin/members").status_code == 200

    client = login(EMAILS["owner"])
    assert owner_codes(client) == [403] * len(OWNER_GETS)
    secret = next(iter(mfa.factors.values()))["secret"]
    result = post(client, "verify", code=otp(secret))
    assert result.status_code == 200 and 3590 <= result.json()["expires_in"] <= 3600
    assert result.json()["required"] is True and result.json()["totp_registered"] is True
    assert client.get("/admin/members").status_code == 200 and 403 not in owner_codes(client)
    # 새 토큰은 HttpOnly 쿠키로만 내려갑니다.
    cookie = next(line for line in result.headers.get_list("set-cookie") if line.startswith(ACCESS_COOKIE))
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "access_token" not in result.text


def test_every_owner_route_is_blocked_until_verified(supabase, mfa):  # noqa: F811
    register(login(EMAILS["owner"]))
    client = login(EMAILS["owner"])
    routes = [
        (method, route.path.replace("{", "").replace("}", ""))
        for entry in SpokeRegistry().entries() if entry.access == "owner"
        for route in entry.router.routes for method in route.methods
    ]
    assert len(routes) >= 15
    for method, path in routes:
        assert client.request(method, path, json={} if method == "POST" else None).status_code == 403, path


@pytest.mark.parametrize("host", ["api.heymugang.com", "saju.heymugang.com", "heymugang-backend.vercel.app"])
def test_every_domain_has_the_same_check(supabase, mfa, host):  # noqa: F811
    client = login(EMAILS["owner"])
    headers = {"Host": host, "Cf-Access-Jwt-Assertion": "forged", "Cf-Access-Authenticated-User-Email": EMAILS["owner"]}
    assert client.get("/admin/members", headers=headers).status_code == 403


@pytest.mark.parametrize("code", ["", "12345", "1234567", "12345a", "１２３４５６", None])
def test_malformed_codes_are_refused(supabase, mfa, code):  # noqa: F811
    assert post(login(EMAILS["owner"]), "verify", code=code).status_code == 422


def test_wrong_codes_are_limited_even_from_other_logins(supabase, mfa):  # noqa: F811
    secret = register(login(EMAILS["owner"]))
    client = login(EMAILS["owner"])
    for _ in range(3):
        assert post(client, "verify", code=wrong(secret)).status_code == 400
    client = login(EMAILS["owner"])
    for _ in range(2):
        assert post(client, "verify", code=wrong(secret)).status_code == 400
    # 한도를 넘으면 맞는 번호도 받지 않습니다.
    assert post(client, "verify", code=otp(secret)).status_code == 429
    assert client.get("/admin/members").status_code == 403


def test_success_clears_previous_failures_and_outage_is_not_counted(supabase, mfa):  # noqa: F811
    secret = register(login(EMAILS["owner"]))
    client = login(EMAILS["owner"])
    for _ in range(4):
        assert post(client, "verify", code=wrong(secret)).status_code == 400
    mfa.fail = "challenge"
    for _ in range(6):
        result = post(client, "verify", code=otp(secret))
        assert result.status_code == 502 and "raw supabase" not in result.text
    mfa.fail = None
    assert post(client, "verify", code=otp(secret)).status_code == 200
    # 회원 단위 실패 기록은 지워집니다(IP 단위 기록은 로그인과 같이 남음).
    assert not [key for key in supabase.failures if key.startswith("t_")]


def test_verification_expires_after_one_hour(supabase, mfa):  # noqa: F811
    register(login(EMAILS["owner"]))
    owner, client, now = member_id(supabase, "owner"), new_client(), int(time.time())
    for age, code in ((3590, 200), (3601, 403), (-3600, 403)):
        client.cookies.set(ACCESS_COOKIE, mfa.issue(owner, uuid.uuid4().hex, "aal2", now - age))
        assert client.get("/admin/members").status_code == code, age


# ---------- 등록 자격 ----------


def test_password_alone_can_not_register(supabase, mfa, monkeypatch):  # noqa: F811
    client = login(EMAILS["owner"])
    assert post(client, "setup", setup_code="guess").status_code == 400
    assert post(client, "setup", code="123456").status_code == 409
    assert post(client, "setup").status_code == 422
    assert post(client, "setup", code="123456", setup_code=SETUP_CODE).status_code == 422
    for value in ("", "short-code"):
        monkeypatch.setenv("OWNER_TOTP_SETUP_CODE", value)
        assert post(client, "setup", setup_code=value or "x").status_code == 403
    assert mfa.factors == {}


def test_setup_code_works_once(supabase, mfa, monkeypatch):  # noqa: F811
    secret = register(login(EMAILS["owner"]))
    client = login(EMAILS["owner"])
    assert post(client, "setup", setup_code=SETUP_CODE).status_code == 400
    assert post(client, "verify", code=otp(secret)).status_code == 200
    # 분실 복구: 새 설정 코드를 넣으면 기존 OTP 를 지우고 다시 등록합니다.
    monkeypatch.setenv("OWNER_TOTP_SETUP_CODE", SETUP_CODE[::-1])
    lost = login(EMAILS["owner"])
    new_secret = register(lost, setup_code=SETUP_CODE[::-1])
    assert len(mfa.factors) == 1 and lost.get("/admin/members").status_code == 200
    # 예전 OTP 로 열어 둔 세션과 예전 번호는 더 이상 통하지 않습니다.
    assert client.get("/admin/members").status_code == 401
    client = login(EMAILS["owner"])
    assert post(client, "verify", code=otp(secret)).status_code == 400
    assert post(client, "verify", code=otp(new_secret)).status_code == 200


def test_replace_with_current_code_keeps_old_until_confirmed(supabase, mfa):  # noqa: F811
    secret = register(login(EMAILS["owner"]))
    client = login(EMAILS["owner"])
    assert post(client, "setup", code=wrong(secret)).status_code == 400
    new_secret = post(client, "setup", code=otp(secret)).json()["secret"]
    other = login(EMAILS["owner"])
    assert post(other, "verify", code=otp(secret)).status_code == 200
    # 그 사이 기존 OTP 로 인증하면 등록 중이던 OTP 는 취소됩니다(실제 Supabase 동작).
    assert post(client, "confirm", code=otp(new_secret)).status_code == 409
    register(login(EMAILS["owner"]), code=otp(secret))
    assert len(mfa.factors) == 1 and secret not in str(mfa.factors)


def test_confirm_needs_the_same_login_and_time(supabase, mfa, monkeypatch):  # noqa: F811
    client = login(EMAILS["owner"])
    secret = post(client, "setup", setup_code=SETUP_CODE).json()["secret"]
    other = login(EMAILS["owner"])
    assert post(other, "confirm", code=otp(secret)).status_code == 409
    other.cookies.set(OWNER_TOTP_COOKIE, client.cookies[OWNER_TOTP_COOKIE])
    assert post(other, "confirm", code=otp(secret)).status_code == 409
    good, now = client.cookies[OWNER_TOTP_COOKIE], time.time()
    for cookie in ("x", "a.b.c", good[:-1] + ("0" if good[-1] != "0" else "1")):
        client.cookies.clear()
        client = login(EMAILS["owner"])
        client.cookies.set(OWNER_TOTP_COOKIE, cookie)
        assert post(client, "confirm", code="123456").status_code == 409
    client = login(EMAILS["owner"])
    secret = post(client, "setup", setup_code=SETUP_CODE).json()["secret"]
    monkeypatch.setattr("facade.auth.service.owner_totp_service.time.time", lambda: now + 700)
    assert post(client, "confirm", code=otp(secret)).status_code == 409


@pytest.mark.parametrize("step", ["DELETE admin", "POST logout", "PUT admin"])
def test_failed_registration_stays_locked_and_can_be_retried(supabase, mfa, step):  # noqa: F811
    client = login(EMAILS["owner"])
    result = post(client, "setup", setup_code=SETUP_CODE)
    # 등록하는 사이 Supabase 에 다른 OTP 가 생긴 경우
    mfa.factors["stray"] = {"id": "stray", "user_id": member_id(supabase, "owner"), "status": "verified", "secret": ""}
    secret = result.json()["secret"]
    mfa.fail = step
    assert post(client, "confirm", code=otp(secret)).status_code in (502, 503)
    assert client.get("/admin/members").status_code == 403
    mfa.fail = None
    assert post(client, "confirm", code=otp(secret)).status_code == 200
    assert client.get("/admin/members").status_code == 200 and "stray" not in mfa.factors


# ---------- 우회 ----------


def test_factor_enrolled_directly_in_supabase_is_not_accepted(supabase, mfa):  # noqa: F811
    attacker = login(EMAILS["owner"])
    token = direct_enroll(mfa, attacker.cookies[ACCESS_COOKIE])
    attacker.cookies.clear()
    attacker.cookies.set(ACCESS_COOKIE, token)
    assert attacker.get("/me").status_code == 200
    assert owner_codes(attacker) == [403] * len(OWNER_GETS)
    assert status(attacker)["totp_registered"] is False
    # OWNER 가 나중에 등록을 마치면 공격자의 OTP 와 aal2 세션은 모두 끝납니다.
    register(login(EMAILS["owner"]))
    assert attacker.get("/admin/members").status_code == 401 and len(mfa.factors) == 1


def test_unapproved_extra_factor_locks_owner_access(supabase, mfa):  # noqa: F811
    client = login(EMAILS["owner"])
    register(client)
    mfa.factors["extra"] = {"id": "extra", "user_id": member_id(supabase, "owner"), "status": "verified", "secret": ""}
    assert client.get("/admin/members").status_code == 403


def test_forged_cookies_are_rejected(supabase, mfa):  # noqa: F811
    register(login(EMAILS["owner"]))
    client = login(EMAILS["owner"])
    # 없어진 Cloudflare 방식의 인증 쿠키도 통하지 않습니다.
    client.cookies.set("naebiseo_owner_access", f"{int(time.time()) + 3600}.{'0' * 64}")
    assert client.get("/admin/members").status_code == 403
    head, body, _ = client.cookies[ACCESS_COOKIE].split(".")
    claims = json.loads(base64.urlsafe_b64decode(body + "=="))
    claims |= {"aal": "aal2", "amr": [{"method": "totp", "timestamp": int(time.time())}]}
    client.cookies.clear()
    client.cookies.set(ACCESS_COOKIE, f"{head}.{b64(json.dumps(claims).encode())}.sig")
    assert client.get("/admin/members").status_code == 401


def test_verification_only_works_in_the_same_login(supabase, mfa):  # noqa: F811
    client = login(EMAILS["owner"])
    register(client)
    assert client.get("/admin/members").status_code == 200
    assert login(EMAILS["owner"]).get("/admin/members").status_code == 403
    token = client.cookies[ACCESS_COOKIE]
    assert client.post("/logout", json={}).status_code == 200 and ACCESS_COOKIE not in client.cookies
    client.cookies.set(ACCESS_COOKIE, token)
    assert client.get("/admin/members").status_code == 401


def test_origin_and_login_are_required(supabase, mfa):  # noqa: F811
    assert new_client().get("/auth/owner-access").status_code == 401
    for action, body in (("verify", {"code": "123456"}), ("setup", {"setup_code": SETUP_CODE}),
                         ("confirm", {"code": "123456"})):
        assert post(new_client(), action, **body).status_code == 401
        client = login(EMAILS["owner"])
        result = client.post(f"/auth/owner-totp/{action}", json=body, headers={"Origin": "https://evil.test"})
        assert result.status_code == 403


# ---------- 켜기·끄기 ----------


@pytest.mark.parametrize("value", [None, "", "false", " FALSE "])
def test_disabled_keeps_existing_owner_access(supabase, mfa, monkeypatch, value):  # noqa: F811
    if value is None:
        monkeypatch.delenv("OWNER_ACCESS_ENABLED")
    else:
        monkeypatch.setenv("OWNER_ACCESS_ENABLED", value)
    client = login(EMAILS["owner"])
    assert 403 not in owner_codes(client) and client.get("/admin/members").status_code == 200
    assert status(client) == {"required": False, "expires_in": 0, "totp_registered": False}
    body = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert client.post("/auth/password", json=body).status_code == 200


def test_unknown_switch_value_stays_protected(supabase, mfa, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OWNER_ACCESS_ENABLED", "ture")
    assert login(EMAILS["owner"]).get("/admin/members").status_code == 403


@pytest.mark.parametrize("value", ["totp", "cloudflare", "other"])
def test_removed_cloudflare_method_can_not_be_selected(supabase, mfa, monkeypatch, value):  # noqa: F811
    """배포 환경에 예전 OWNER_ACCESS_METHOD 가 남아 있어도 Google OTP 만 씁니다."""
    monkeypatch.setenv("OWNER_ACCESS_METHOD", value)
    client = login(EMAILS["owner"])
    assert client.get("/admin/members").status_code == 403
    for action in ("start", "callback"):
        body = {"return_to": "owner", "code": "x", "state": "y"}
        assert client.post(f"/auth/owner-access/{action}", json=body).status_code == 404
    register(client)
    assert client.get("/admin/members").status_code == 200


# ---------- 비밀번호 변경, 다른 역할 ----------


@pytest.mark.parametrize("enabled", ["true", "false"])
def test_owner_password_change_after_registration(supabase, mfa, monkeypatch, enabled):  # noqa: F811
    secret = register(login(EMAILS["owner"]))
    monkeypatch.setenv("OWNER_ACCESS_ENABLED", enabled)
    client, body = login(EMAILS["owner"]), {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    if enabled == "true":
        assert client.post("/auth/password", json=body).status_code == 403
        assert post(client, "verify", code=otp(secret)).status_code == 200
    other = login(EMAILS["owner"])
    assert client.post("/auth/password", json={**body, "current_password": "wrong"}).status_code == 400
    assert client.post("/auth/password", json=body).status_code == 200
    assert supabase.users[member_id(supabase, "owner")]["password"] == NEW_PASSWORD
    assert client.get("/me").status_code == 200 and other.get("/me").status_code == 401
    if enabled == "true":
        assert client.get("/admin/members").status_code == 403


def test_owner_with_temporary_password_can_verify_and_change(supabase, mfa):  # noqa: F811
    secret = register(login(EMAILS["owner"]))
    supabase.profiles[member_id(supabase, "owner")]["must_change_password"] = True
    client, body = login(EMAILS["owner"]), {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert client.post("/auth/password", json=body).status_code == 403
    assert post(client, "verify", code=otp(secret)).status_code == 200
    assert client.get("/admin/members").status_code == 403
    assert client.post("/auth/password", json=body).status_code == 200


def test_other_roles_are_unchanged(supabase, mfa):  # noqa: F811
    register(login(EMAILS["owner"]))
    for role, admin_status in (("admin", 200), ("user", 403)):
        client = login(EMAILS[role])
        assert client.get("/me").json()["role"] == role
        assert client.get("/admin/stats").status_code == admin_status
        assert owner_codes(client) == [403] * len(OWNER_GETS)
        assert client.get("/auth/owner-access").status_code == 403
        for action, body in (("verify", {"code": "123456"}), ("setup", {"setup_code": SETUP_CODE}),
                             ("confirm", {"code": "123456"})):
            assert post(client, action, **body).status_code == 403
        body = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
        assert client.post("/auth/password", json=body).status_code == 200
    owner = login(EMAILS["owner"])
    assert owner.get("/me").status_code == owner.get("/admin/stats").status_code == 200


def test_secrets_are_not_logged(supabase, mfa, caplog):  # noqa: F811
    caplog.set_level(logging.DEBUG)
    client = login(EMAILS["owner"])
    post(client, "setup", setup_code="guessed-setup-code")
    secret = register(client)
    client = login(EMAILS["owner"])
    code, bad = otp(secret), wrong(secret)
    post(client, "verify", code=bad)
    post(client, "verify", code=code)
    assert "owner totp registered" in caplog.text and "owner totp granted" in caplog.text
    for value in (secret, SETUP_CODE, "guessed-setup-code", code, bad, client.cookies[ACCESS_COOKIE], EMAILS["owner"]):
        assert value not in caplog.text
