import base64
import hashlib
import json
import time
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from facade.auth.service.google_login_service import OAUTH_COOKIE
from spokes.member.test_member import EMAILS, NEW_PASSWORD, member_id, new_client, supabase  # noqa: F401

CLIENT_ID = "test-client.apps.googleusercontent.com"
MEMBER = EMAILS["user"]


def encode(value: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")


class FakeGoogle:
    """테스트 전용: Google 토큰 서버. 실제 Google 에 접속하지 않습니다."""

    def __init__(self):
        self.claims: dict = {}
        self.status = 200
        self.requests: list[dict] = []
        self.supabase_calls: list[str] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append({key: values[0] for key, values in parse_qs(request.content.decode()).items()})
        if self.status != 200:
            return httpx.Response(self.status, json={"error": "invalid_grant"})
        return httpx.Response(200, json={"id_token": f"{encode({})}.{encode(self.claims)}.sig", "access_token": "ga"})


@pytest.fixture
def google(supabase, monkeypatch):  # noqa: F811
    fake, original = FakeGoogle(), supabase.handle
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRET", "test-secret")

    def route(request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth2.googleapis.com":
            return fake.handle(request)
        fake.supabase_calls.append(f"{request.url.path}?{request.url.query.decode()}")
        return original(request)

    monkeypatch.setattr(supabase, "handle", route)
    return fake


def start(client) -> dict[str, str]:
    result = client.post("/auth/google/start", json={})
    assert result.status_code == 200, result.text
    return {key: values[0] for key, values in parse_qs(urlsplit(result.json()["authorization_url"]).query).items()}


def finish(google, client=None, email=MEMBER, state=None, **claims):
    client = client or new_client()
    query = start(client)
    now = int(time.time())
    google.claims = {
        "iss": "https://accounts.google.com", "aud": CLIENT_ID, "sub": "1", "iat": now, "exp": now + 3600,
        "nonce": query["nonce"], "email": email, "email_verified": True, **claims,
    }
    return client.post("/auth/google/callback", json={"code": "code", "state": state or query["state"]})


def session_requested(google) -> bool:
    return any("grant_type=id_token" in call for call in google.supabase_calls)


def test_registered_member_logs_in_with_existing_role(supabase, google):  # noqa: F811
    client, before = new_client(), dict(supabase.profiles)
    result = finish(google, client, email=MEMBER.upper())
    assert result.status_code == 200, result.text
    assert result.json()["role"] == "user" and result.json()["is_admin"] is False
    # 토큰은 HttpOnly 쿠키로만 내려갑니다.
    token = next(iter(supabase.sessions))
    assert token not in result.text and "HttpOnly" in result.headers["set-cookie"]
    assert client.get("/me").json() == result.json()
    assert client.get("/admin/members").status_code == 403
    assert supabase.profiles == before and OAUTH_COOKIE not in client.cookies
    assert ("auth", "login") in [(row["service"], row["activity_type"]) for row in supabase.activities]


def test_pkce_and_cookie(supabase, google):  # noqa: F811
    client = new_client()
    query = start(client)
    assert query["redirect_uri"] == "http://127.0.0.1:5173/auth/callback"
    client.post("/auth/google/callback", json={"code": "code", "state": query["state"]})
    digest = hashlib.sha256(google.requests[0]["code_verifier"].encode()).digest()
    assert base64.urlsafe_b64encode(digest).decode().rstrip("=") == query["code_challenge"]


def test_unregistered_email_creates_nothing(supabase, google):  # noqa: F811
    before = set(supabase.users)
    assert finish(google, email="stranger@gmail.com").status_code == 403
    assert set(supabase.users) == before and not supabase.sessions and not session_requested(google)


@pytest.mark.parametrize("fields", [{"login_allowed": False}, {"must_change_password": True}])
def test_inactive_member_is_blocked(supabase, google, fields):  # noqa: F811
    supabase.profiles[member_id(supabase, "user")].update(fields)
    assert finish(google).status_code == 403 and not session_requested(google)


def test_auth_user_without_profile_or_confirmation_is_blocked(supabase, google):  # noqa: F811
    supabase.add_user("outsider@gmail.com", NEW_PASSWORD)
    assert finish(google, email="outsider@gmail.com").status_code == 403
    supabase.users[member_id(supabase, "user")]["email_confirmed_at"] = None
    assert finish(google).status_code == 403 and not session_requested(google)


@pytest.mark.parametrize("role", ["owner", "admin"])
def test_admin_accounts_cannot_use_membership_login(supabase, google, role):  # noqa: F811
    client = new_client()
    assert finish(google, client, email=EMAILS[role]).status_code == 403
    assert client.get("/me").status_code == 401 and not session_requested(google)


@pytest.mark.parametrize("claims", [
    {"iss": "https://evil.test"}, {"aud": "other"}, {"azp": "other"}, {"exp": 1}, {"nonce": "other"},
    {"iat": 99999999999}, {"sub": ""},
])
def test_invalid_token_is_rejected(supabase, google, claims):  # noqa: F811
    assert finish(google, **claims).status_code == 401 and not session_requested(google)


@pytest.mark.parametrize("verified", [False, None, "true"])
def test_unverified_email_is_rejected(supabase, google, verified):  # noqa: F811
    assert finish(google, email_verified=verified).status_code == 403 and not session_requested(google)


def test_state_must_match_starting_browser(supabase, google):  # noqa: F811
    assert finish(google, state="forged").status_code == 400
    result = new_client().post("/auth/google/callback", json={"code": "code", "state": "x"})
    assert result.status_code == 400 and not google.requests


def test_expired_start_is_rejected(supabase, google, monkeypatch):  # noqa: F811
    client = new_client()
    query, now = start(client), time.time()
    monkeypatch.setattr("facade.auth.service.google_login_service.time.time", lambda: now + 601)
    result = client.post("/auth/google/callback", json={"code": "code", "state": query["state"]})
    assert result.status_code == 400 and not google.requests


def test_session_of_other_user_is_revoked(supabase, google, monkeypatch):  # noqa: F811
    route = supabase.handle

    def swapped(request: httpx.Request) -> httpx.Response:
        result = route(request)
        if "grant_type=id_token" not in str(request.url):
            return result
        body = result.json()
        return httpx.Response(200, json={**body, "user": {**body["user"], "id": member_id(supabase, "owner")}})

    monkeypatch.setattr(supabase, "handle", swapped)
    assert finish(google).status_code == 403 and not supabase.sessions


def session_cookie(fake, role: str, method: str):
    """Supabase 에서 직접 받은 세션 토큰을 쿠키에 넣은 브라우저"""
    token = f"{encode({})}.{encode({'amr': [{'method': method, 'timestamp': 1}]})}.sig"
    fake.sessions[token] = member_id(fake, role)
    client = new_client()
    client.cookies.set("naebiseo_access", token)
    return client


@pytest.mark.parametrize("role", ["owner", "admin"])
def test_direct_google_session_never_opens_admin(supabase, google, role):  # noqa: F811
    blocked = session_cookie(supabase, role, "oauth")
    assert blocked.get("/me").status_code == blocked.get("/admin/stats").status_code == 401
    allowed = session_cookie(supabase, role, "password")
    assert allowed.get("/me").json()["role"] == role and allowed.get("/admin/stats").status_code == 200


def test_direct_google_session_without_profile_is_rejected(supabase, google):  # noqa: F811
    client = session_cookie(supabase, "user", "oauth")
    assert client.get("/me").status_code == 200
    supabase.profiles.pop(member_id(supabase, "user"))
    assert client.get("/me").status_code == 401


def test_signature_rejected_by_supabase_gives_no_session(supabase, google, monkeypatch):  # noqa: F811
    route = supabase.handle
    monkeypatch.setattr(supabase, "handle", lambda request: (
        httpx.Response(400, json={"error": "invalid request", "error_description": "Bad ID token"})
        if "grant_type=id_token" in str(request.url) else route(request)
    ))
    client = new_client()
    result = finish(google, client)
    assert result.status_code == 401 and "naebiseo_access" not in client.cookies and not supabase.sessions


def test_google_rejection_and_missing_settings(supabase, google, monkeypatch):  # noqa: F811
    google.status = 400
    assert finish(google).status_code == 401
    monkeypatch.delenv("GOOGLE_OAUTH_CLIENT_SECRET")
    assert new_client().post("/auth/google/start", json={}).status_code == 503


def test_other_origin_is_rejected(supabase, google):  # noqa: F811
    result = new_client().post("/auth/google/start", json={}, headers={"Origin": "https://evil.test"})
    assert result.status_code == 403
