"""OWNER 추가 인증(Cloudflare Access): 꺼짐이 기본값인지, 켰을 때 OWNER API 만 막는지, 위조·도용을 거부하는지 확인합니다."""

import base64
import hashlib
import hmac
import json
import logging
import time
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
from cryptography.hazmat.primitives.hashes import SHA256

from facade.auth.service.owner_access_service import OWNER_ACCESS_COOKIE, OWNER_OAUTH_COOKIE
from hub.spoke_registry import SpokeRegistry
from spokes.member.test_member import (  # noqa: F401
    EMAILS, NEW_PASSWORD, PASSWORD, login, member_id, new_client, supabase,
)

TEAM = "test-team.cloudflareaccess.com"
CLIENT_ID = "test-client-id"
SECRET = "test-client-secret"
# 추가 인증 이메일은 OWNER 로그인 이메일과 달라도 됩니다.
ALLOWED_EMAIL = "owner-otp@example.com"
ISSUER = f"https://{TEAM}/cdn-cgi/access/sso/oidc/{CLIENT_ID}"
OWNER_GETS = ["/admin/members", "/admin/activity-logs", "/admin/mailbox", "/admin/mailbox/unread-count",
              "/admin/saju/requests"]


# ---------- 테스트용 RSA 키(실행할 때마다 새로 만들며 저장하지 않음) ----------


class RsaKey:
    def __init__(self, bits: int = 2048):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=bits)
        self.n = self.key.public_key().public_numbers().n
        self.size = bits // 8

    def jwk(self, kid: str = "k1") -> dict:
        return {"kid": kid, "kty": "RSA", "alg": "RS256", "n": b64(self.n.to_bytes(self.size, "big")), "e": "AQAB"}

    def sign(self, message: bytes) -> bytes:
        return self.key.sign(message, PKCS1v15(), SHA256())


def b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


KEY = RsaKey()


class FakeCloudflare:
    """테스트 전용: Cloudflare Access 토큰·공개키 서버. 실제 Cloudflare 에 접속하지 않습니다."""

    def __init__(self):
        self.claims: dict = {}
        self.header = {"alg": "RS256", "kid": "k1"}
        self.signer = KEY
        self.keys = [KEY.jwk()]
        self.tamper = lambda token: token
        self.status = 200
        self.requests: list[dict] = []

    def token(self) -> str:
        head, body = (b64(json.dumps(part).encode()) for part in (self.header, self.claims))
        return self.tamper(f"{head}.{body}.{b64(self.signer.sign(f'{head}.{body}'.encode()))}")

    def handle(self, request: httpx.Request) -> httpx.Response:
        if str(request.url) == f"{ISSUER}/jwks":
            return httpx.Response(200, json={"keys": self.keys})
        assert str(request.url) == f"{ISSUER}/token"
        self.requests.append({key: values[0] for key, values in parse_qs(request.content.decode()).items()})
        if self.status != 200:
            return httpx.Response(self.status, json={"error": "invalid_grant"})
        return httpx.Response(200, json={"id_token": self.token(), "access_token": "cf-access-token"})


@pytest.fixture
def cloudflare(supabase, monkeypatch):  # noqa: F811
    fake, original = FakeCloudflare(), supabase.handle
    for name, value in {
        "OWNER_ACCESS_ENABLED": "true", "OWNER_ACCESS_EMAIL": ALLOWED_EMAIL.upper(), "CF_ACCESS_TEAM_DOMAIN": TEAM,
        "CF_ACCESS_CLIENT_ID": CLIENT_ID, "CF_ACCESS_CLIENT_SECRET": SECRET,
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(
        supabase, "handle", lambda request: fake.handle(request) if request.url.host == TEAM else original(request)
    )
    return fake


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in ("OWNER_ACCESS_ENABLED", "OWNER_ACCESS_METHOD", "OWNER_ACCESS_EMAIL", "CF_ACCESS_TEAM_DOMAIN", "CF_ACCESS_CLIENT_ID",
                 "CF_ACCESS_CLIENT_SECRET"):
        monkeypatch.delenv(name, raising=False)


def start(client, return_to: str = "owner") -> dict[str, str]:
    result = client.post("/auth/owner-access/start", json={"return_to": return_to})
    assert result.status_code == 200, result.text
    url = urlsplit(result.json()["authorization_url"])
    assert f"{url.scheme}://{url.netloc}{url.path}" == f"{ISSUER}/authorization"
    return {key: values[0] for key, values in parse_qs(url.query).items()}


def verify(cloudflare, client, return_to: str = "owner", state: str | None = None, **claims):
    query, now = start(client, return_to), int(time.time())
    cloudflare.claims = {
        "iss": ISSUER, "aud": CLIENT_ID, "sub": "cf-user", "iat": now, "exp": now + 300, "nonce": query["nonce"],
        "email": ALLOWED_EMAIL, **claims,
    }
    return client.post("/auth/owner-access/callback", json={"code": "cf-code", "state": state or query["state"]})


def owner_codes(client) -> list[int]:
    return [client.get(path).status_code for path in OWNER_GETS]


def reasons(caplog) -> list[str]:
    prefix = "owner access rejected: reason="
    messages = [record.getMessage() for record in caplog.records]
    return [message.removeprefix(prefix).split()[0] for message in messages if message.startswith(prefix)]


# ---------- 기본값: 꺼짐 ----------


@pytest.mark.parametrize("value", [None, "", "false", " FALSE "])
def test_disabled_keeps_existing_owner_access(supabase, monkeypatch, value):  # noqa: F811
    if value is not None:
        monkeypatch.setenv("OWNER_ACCESS_ENABLED", value)
    client = login(EMAILS["owner"])
    assert 403 not in owner_codes(client) and client.get("/admin/members").status_code == 200
    assert client.get("/auth/owner-access").json() == {
        "required": False, "expires_in": 0, "method": "cloudflare", "totp_registered": False,
    }
    assert client.post("/auth/owner-access/start", json={"return_to": "owner"}).status_code == 409
    body = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert client.post("/auth/password", json=body).status_code == 200


# ---------- 켜짐: OWNER API 는 추가 인증 필요 ----------


def test_every_owner_route_is_blocked_until_verified(supabase, cloudflare):  # noqa: F811
    client = login(EMAILS["owner"])
    routes = [
        (method, route.path.replace("{", "").replace("}", ""))
        for entry in SpokeRegistry().entries() if entry.access == "owner"
        for route in entry.router.routes for method in route.methods
    ]
    assert len(routes) >= 15
    for method, path in routes:
        assert client.request(method, path, json={} if method == "POST" else None).status_code == 403, path
    assert client.get("/auth/owner-access").json() == {
        "required": True, "expires_in": 0, "method": "cloudflare", "totp_registered": False,
    }

    result = verify(cloudflare, client)
    assert result.status_code == 200 and result.json() == {"return_path": "/admin/owner"}
    assert client.get("/admin/members").status_code == 200 and 403 not in owner_codes(client)
    assert 3590 <= client.get("/auth/owner-access").json()["expires_in"] <= 3600
    # 인증 결과는 HttpOnly 쿠키로만, 1시간만 내려갑니다. 토큰은 응답·쿠키에 없습니다.
    cookie = next(line for line in result.headers.get_list("set-cookie") if line.startswith(OWNER_ACCESS_COOKIE))
    assert "HttpOnly" in cookie and "Max-Age=3600" in cookie and "SameSite=lax" in cookie and "Domain" not in cookie
    assert OWNER_OAUTH_COOKIE not in client.cookies
    for secret in (cloudflare.token(), "cf-access-token", ALLOWED_EMAIL):
        assert secret not in result.text and secret not in str(result.headers)


def test_request_uses_pkce_and_registered_redirect(supabase, cloudflare):  # noqa: F811
    client = login(EMAILS["owner"])
    query = start(client)
    assert query["redirect_uri"] == "http://127.0.0.1:5173/auth/owner-callback"
    assert query["scope"] == "openid email" and query["code_challenge_method"] == "S256"
    client.post("/auth/owner-access/callback", json={"code": "cf-code", "state": query["state"]})
    sent = cloudflare.requests[0]
    assert b64(hashlib.sha256(sent["code_verifier"].encode()).digest()) == query["code_challenge"]
    assert sent["client_secret"] == SECRET and sent["redirect_uri"] == query["redirect_uri"]


@pytest.mark.parametrize(("return_to", "path"), [("saju", "/admin/saju"), ("account", "/account")])
def test_return_path_is_fixed(supabase, cloudflare, return_to, path):  # noqa: F811
    assert verify(cloudflare, login(EMAILS["owner"]), return_to).json() == {"return_path": path}


def test_return_path_rejects_other_addresses(supabase, cloudflare):  # noqa: F811
    result = login(EMAILS["owner"]).post("/auth/owner-access/start", json={"return_to": "https://evil.test"})
    assert result.status_code == 422


# ---------- 다른 역할에는 영향 없음 ----------


def test_other_roles_are_unchanged(supabase, cloudflare):  # noqa: F811
    for role, admin_status in (("admin", 200), ("user", 403)):
        client = login(EMAILS[role])
        assert client.get("/me").json()["role"] == role
        assert client.get("/admin/stats").status_code == admin_status
        assert owner_codes(client) == [403] * len(OWNER_GETS)
        assert client.get("/auth/owner-access").status_code == 403
        assert client.post("/auth/owner-access/start", json={"return_to": "owner"}).status_code == 403
        body = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
        assert client.post("/auth/password", json=body).status_code == 200
    assert new_client().get("/auth/owner-access").status_code == 401
    # OWNER 도 팀원용 관리자 페이지와 로그인은 추가 인증 없이 그대로 씁니다.
    owner = login(EMAILS["owner"])
    assert owner.get("/me").status_code == owner.get("/admin/stats").status_code == 200


# ---------- 비밀번호 변경 ----------


def test_owner_password_change_needs_verification(supabase, cloudflare):  # noqa: F811
    client, body = login(EMAILS["owner"]), {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert client.post("/auth/password", json=body).status_code == 403
    assert supabase.users[member_id(supabase, "owner")]["password"] == PASSWORD
    assert verify(cloudflare, client, "account").status_code == 200
    assert client.post("/auth/password", json=body).status_code == 200
    # 새 세션이 발급되므로 추가 인증도 다시 해야 합니다.
    assert OWNER_ACCESS_COOKIE not in client.cookies and client.get("/admin/members").status_code == 403


def test_owner_with_temporary_password_can_verify_and_change(supabase, cloudflare):  # noqa: F811
    supabase.profiles[member_id(supabase, "owner")]["must_change_password"] = True
    client, body = login(EMAILS["owner"]), {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert client.post("/auth/password", json=body).status_code == 403
    assert verify(cloudflare, client).status_code == 200
    assert client.get("/admin/members").status_code == 403
    assert client.post("/auth/password", json=body).status_code == 200


# ---------- 세션 연결·우회 ----------


def test_proof_only_works_in_the_same_login(supabase, cloudflare):  # noqa: F811
    client = login(EMAILS["owner"])
    verify(cloudflare, client)
    proof = client.cookies[OWNER_ACCESS_COOKIE]

    other_login = login(EMAILS["owner"])
    other_login.cookies.set(OWNER_ACCESS_COOKIE, proof)
    assert other_login.get("/admin/members").status_code == 403
    assert client.post("/logout", json={}).status_code == 200 and OWNER_ACCESS_COOKIE not in client.cookies
    # 추가 인증 쿠키만으로는 아무것도 열리지 않습니다.
    alone = new_client()
    alone.cookies.set(OWNER_ACCESS_COOKIE, proof)
    assert alone.get("/admin/members").status_code == 401


def test_state_of_other_login_is_rejected(supabase, cloudflare, caplog):  # noqa: F811
    first, second = login(EMAILS["owner"]), login(EMAILS["owner"])
    query = start(first)
    second.cookies.set(OWNER_OAUTH_COOKIE, first.cookies[OWNER_OAUTH_COOKIE])
    result = second.post("/auth/owner-access/callback", json={"code": "c", "state": query["state"]})
    assert result.status_code == 400 and reasons(caplog) == ["cookie_invalid"] and not cloudflare.requests


def test_proof_expires_after_one_hour_and_cannot_be_extended(supabase, cloudflare, monkeypatch):  # noqa: F811
    client = login(EMAILS["owner"])
    verify(cloudflare, client)
    proof, now = client.cookies[OWNER_ACCESS_COOKIE], time.time()
    token = client.cookies["naebiseo_access"]

    def status(value: str) -> int:
        # 브라우저의 쿠키 만료와 관계없이 서버가 직접 막는지 확인합니다.
        cookies = {"Cookie": f"naebiseo_access={token}; {OWNER_ACCESS_COOKIE}={value}"}
        return new_client().get("/admin/members", headers=cookies).status_code

    assert status(proof) == 200
    expires_at, signature = proof.split(".")
    forged = [f"{int(expires_at) + 9999}.{signature}", f"{expires_at}.{'0' * 64}", expires_at, "", "a.b", "9" * 5000]
    assert [status(value) for value in forged] == [403] * len(forged)
    monkeypatch.setattr("facade.auth.service.owner_access_service.time.time", lambda: now + 3601)
    assert status(proof) == 403


@pytest.mark.parametrize("host", ["api.heymugang.com", "saju.heymugang.com", "heymugang-backend.vercel.app"])
def test_every_domain_has_the_same_check(supabase, cloudflare, host):  # noqa: F811
    token = login(EMAILS["owner"]).cookies["naebiseo_access"]
    headers = {
        "Host": host, "Cookie": f"naebiseo_access={token}", "Cf-Access-Jwt-Assertion": "forged",
        "Cf-Access-Authenticated-User-Email": ALLOWED_EMAIL,
    }
    assert new_client().get("/admin/members", headers=headers).status_code == 403


def test_changing_settings_ends_existing_proofs(supabase, cloudflare, monkeypatch):  # noqa: F811
    client = login(EMAILS["owner"])
    verify(cloudflare, client)
    monkeypatch.setenv("OWNER_ACCESS_EMAIL", "someone-else@example.com")
    assert client.get("/admin/members").status_code == 403


# ---------- 토큰 검증 ----------


@pytest.mark.parametrize(("claims", "reason"), [
    ({"iss": "https://evil.cloudflareaccess.com"}, "token_issuer"),
    ({"aud": "other"}, "token_audience"),
    ({"aud": [CLIENT_ID, "other"]}, "token_audience"),
    ({"exp": 1}, "token_expired"),
    ({"iat": 99999999999}, "token_issued_at"),
    ({"nonce": "other"}, "token_nonce"),
    ({"sub": ""}, "token_subject"),
    ({"sub": None}, "token_claims"),
    ({"nbf": 99999999999}, "token_issued_at"),
    ({"email": "attacker@example.com"}, "email_not_allowed"),
    ({"email": ""}, "email_not_allowed"),
    ({"email": EMAILS["owner"]}, "email_not_allowed"),
    ({"email_verified": False}, "email_not_allowed"),
])
def test_invalid_claims_are_rejected(supabase, cloudflare, caplog, claims, reason):  # noqa: F811
    client = login(EMAILS["owner"])
    assert verify(cloudflare, client, **claims).status_code in (401, 403)
    assert reasons(caplog) == [reason] and client.get("/admin/members").status_code == 403


@pytest.mark.parametrize("name", ["iss", "aud", "exp", "iat", "sub", "nonce", "email"])
def test_missing_claims_are_rejected(supabase, cloudflare, name):  # noqa: F811
    client, sign = login(EMAILS["owner"]), cloudflare.token
    cloudflare.token = lambda: (cloudflare.claims.pop(name, None), sign())[1]
    assert verify(cloudflare, client).status_code in (401, 403)
    assert client.get("/admin/members").status_code == 403


def use_other_signer(fake):
    fake.signer = RsaKey()


def use_weak_key(fake):
    fake.signer = RsaKey(1024)
    fake.keys = [fake.signer.jwk()]


def sign_with_public_key(fake):
    """알고리즘 혼동 공격: 공개키를 HS256 비밀키처럼 써서 서명합니다."""
    fake.header.update(alg="HS256")
    public = json.dumps(fake.keys[0]).encode()
    fake.signer = type("Hmac", (), {"sign": lambda self, message: hmac.new(public, message, hashlib.sha256).digest()})()


def embed_own_key(fake):
    """토큰 헤더에 공격자의 공개키를 넣습니다. 서버는 Cloudflare 에서 받은 키만 써야 합니다."""
    fake.signer = RsaKey()
    fake.header.update(jwk=fake.signer.jwk(), jku="https://evil.test/jwks")


def change_payload(fake):
    def tamper(token: str) -> str:
        head, body, signature = token.split(".")
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return f"{head}.{b64(json.dumps({**claims, 'extra': 1}).encode())}.{signature}"
    fake.tamper = tamper


@pytest.mark.parametrize("break_token", [
    use_other_signer, use_weak_key, change_payload, sign_with_public_key, embed_own_key,
    lambda fake: fake.header.update(alg="none"),
    lambda fake: fake.header.update(alg="HS256"),
    lambda fake: fake.header.update(kid="unknown"),
    lambda fake: fake.header.pop("kid"),
    lambda fake: fake.keys.clear(),
    lambda fake: fake.keys[0].update(kty="EC"),
    lambda fake: fake.keys[0].pop("n"),
    lambda fake: setattr(fake, "tamper", lambda token: token.rsplit(".", 1)[0] + "."),
    lambda fake: setattr(fake, "tamper", lambda token: "not-a-jwt"),
    lambda fake: setattr(fake, "tamper", lambda token: "W10.W10.AA"),
])
def test_invalid_signature_is_rejected(supabase, cloudflare, caplog, break_token):  # noqa: F811
    client = login(EMAILS["owner"])
    break_token(cloudflare)
    assert verify(cloudflare, client).status_code == 401
    assert reasons(caplog) == ["token_signature"] and client.get("/admin/members").status_code == 403


def test_state_and_expiry_are_checked(supabase, cloudflare, caplog, monkeypatch):  # noqa: F811
    client = login(EMAILS["owner"])
    assert verify(cloudflare, client, state="forged").status_code == 400
    client.cookies.delete(OWNER_OAUTH_COOKIE)
    assert client.post("/auth/owner-access/callback", json={"code": "c", "state": "x"}).status_code == 400
    query, now = start(client), time.time()
    headers = {"Cookie": "; ".join(f"{name}={client.cookies[name]}" for name in ("naebiseo_access", OWNER_OAUTH_COOKIE))}
    monkeypatch.setattr("facade.auth.service.owner_access_service.time.time", lambda: now + 601)
    late = new_client().post("/auth/owner-access/callback", json={"code": "c", "state": query["state"]}, headers=headers)
    assert late.status_code == 400 and reasons(caplog) == ["state_mismatch", "cookie_missing", "expired"]
    assert not cloudflare.requests


def test_code_can_not_be_replayed(supabase, cloudflare):  # noqa: F811
    client = login(EMAILS["owner"])
    query = start(client)
    verify(cloudflare, client)
    assert client.post("/auth/owner-access/callback", json={"code": "cf-code", "state": query["state"]}).status_code == 400


def test_cloudflare_failures_and_logs(supabase, cloudflare, caplog, monkeypatch):  # noqa: F811
    caplog.set_level(logging.DEBUG)
    client = login(EMAILS["owner"])
    cloudflare.status = 400
    assert verify(cloudflare, client).status_code == 401 and reasons(caplog) == ["code_exchange_failed"]
    cloudflare.status = 200
    assert verify(cloudflare, client).status_code == 200 and "owner access granted" in caplog.text

    def broken(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(str(request.url), request=request)

    query = start(client)
    monkeypatch.setattr(cloudflare, "handle", broken)
    body = {"code": "cf-code", "state": query["state"]}
    assert client.post("/auth/owner-access/callback", json=body).status_code == 502
    assert reasons(caplog)[-1] == "service_error"
    secrets_used = [SECRET, ALLOWED_EMAIL, EMAILS["owner"], "cf-code", "cf-access-token", cloudflare.token(),
                    client.cookies["naebiseo_access"], member_id(supabase, "owner")]
    secrets_used += [sent["code_verifier"] for sent in cloudflare.requests]
    assert not [value for value in secrets_used if value in caplog.text]


# ---------- 설정 오류와 복구 ----------


@pytest.mark.parametrize(("name", "value"), [
    ("OWNER_ACCESS_EMAIL", ""), ("CF_ACCESS_CLIENT_SECRET", ""), ("CF_ACCESS_CLIENT_ID", "bad/id"),
    ("CF_ACCESS_TEAM_DOMAIN", "https://evil.test"), ("CF_ACCESS_TEAM_DOMAIN", "x.cloudflareaccess.com.evil.test"),
])
def test_wrong_settings_block_owner_only_and_can_be_recovered(supabase, cloudflare, caplog, monkeypatch, name, value):  # noqa: F811,E501
    monkeypatch.setenv(name, value)
    owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
    owner.cookies.set(OWNER_ACCESS_COOKIE, "9999999999.x")
    assert owner.get("/admin/members").status_code == 503
    assert owner.post("/auth/owner-access/start", json={"return_to": "owner"}).status_code == 503
    assert name in caplog.text and (not value or value not in caplog.text)
    assert owner.get("/me").status_code == admin.get("/admin/stats").status_code == 200
    # 복구: 스위치만 끄면 다른 설정이 잘못되어 있어도 기존 OWNER 로그인으로 돌아갑니다.
    monkeypatch.setenv("OWNER_ACCESS_ENABLED", "false")
    assert owner.get("/admin/members").status_code == 200


def test_unknown_switch_value_stays_protected(supabase, cloudflare, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OWNER_ACCESS_ENABLED", "ture")
    assert login(EMAILS["owner"]).get("/admin/members").status_code == 403
