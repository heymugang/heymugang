"""서버 로그에 인증키·토큰·개인정보가 남지 않는지, Google 로그인 실패 사유는 남는지 확인합니다."""

import logging
import time

import httpx
import pytest

from persona.service.data_download_service import DataDownloadService
from spokes.member.test_google_login import finish, google, start  # noqa: F401
from spokes.member.test_member import EMAILS, PASSWORD, member_id, new_client, supabase  # noqa: F401

KASI_KEY = "kasi-key-must-not-be-logged"
SAJU_PATH = "/saju/lunar-calendar?birth_date=2000-01-01"
KASI_ITEM = {
    "lunYear": "1999", "lunMonth": "11", "lunDay": "25", "lunLeapmonth": "평", "lunSecha": "기묘(己卯)",
    "lunWolgeon": "병자(丙子)", "lunIljin": "무오(戊午)", "solWeek": "토",
}


@pytest.fixture(autouse=True)
def vercel_like_logging(caplog):
    # Vercel 은 루트 로거를 INFO 로 두고 모든 로그를 수집합니다. 가장 자세한 DEBUG 로 더 엄격하게 확인합니다.
    caplog.set_level(logging.DEBUG)


def kasi_body(code="00", message="NORMAL SERVICE."):
    return {"response": {"header": {"resultCode": code, "resultMsg": message}, "body": {"items": {"item": KASI_ITEM}}}}


def request_saju(supabase, monkeypatch, answer):  # noqa: F811
    monkeypatch.setenv("KASI_API_KEY", KASI_KEY)
    original, sent = supabase.handle, []

    def route(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/rest/v1/saju_requests":
            return httpx.Response(201, json=[{"id": "request-1"}])
        if request.url.host != "apis.data.go.kr":
            return original(request)
        sent.append(request.url.params["serviceKey"])
        return answer(request)

    monkeypatch.setattr(supabase, "handle", route)
    result = new_client().get(SAJU_PATH)
    assert sent == [KASI_KEY]
    return result


def test_saju_success_does_not_log_key(supabase, monkeypatch, caplog):  # noqa: F811
    result = request_saju(supabase, monkeypatch, lambda request: httpx.Response(200, json=kasi_body()))
    assert result.status_code == 200 and result.json()["lunar_day"] == 25
    assert KASI_KEY not in caplog.text and "apis.data.go.kr" not in caplog.text


def connection_failure(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError(f"failed: {request.url}", request=request)


@pytest.mark.parametrize(("answer", "logged"), [
    (connection_failure, "KASI request failed: ConnectError"),
    (lambda request: httpx.Response(500, text=f"<e>{request.url}</e>"), "KASI unexpected response: status=500"),
    (lambda request: httpx.Response(200, json=kasi_body("30", f"BAD KEY {KASI_KEY}")), "KASI error: code=30"),
])
def test_saju_errors_do_not_log_key(supabase, monkeypatch, caplog, answer, logged):  # noqa: F811
    result = request_saju(supabase, monkeypatch, answer)
    assert result.status_code == 502 and logged in caplog.text
    assert KASI_KEY not in caplog.text and KASI_KEY not in result.text


def test_download_script_error_hides_key(monkeypatch):
    monkeypatch.setenv("KASI_API_KEY", KASI_KEY)

    class BrokenSession:
        def get(self, url, params, timeout):
            raise ConnectionError(f"{url}?ServiceKey={params['ServiceKey']}")

    with pytest.raises(RuntimeError) as caught:
        DataDownloadService()._fetch_month_with_retry(BrokenSession(), 2000, 1, max_retries=1)
    assert caught.value.__suppress_context__ and KASI_KEY not in str(caught.value)


def test_auth_connection_error_is_not_chained(supabase, monkeypatch, caplog):  # noqa: F811
    monkeypatch.setattr(supabase, "handle", lambda request: connection_failure(request))
    client = new_client()
    client.cookies.set("naebiseo_access", "a.secret-token.c")
    assert client.get("/me").status_code == 502
    assert "auth request failed: ConnectError" in caplog.text and "secret-token" not in caplog.text


def test_email_login_does_not_log_credentials(supabase, caplog):  # noqa: F811
    result = new_client().post("/login", json={"email": EMAILS["user"], "password": PASSWORD})
    assert result.status_code == 200
    for value in (EMAILS["user"], PASSWORD, "test-service", "test-public", *supabase.sessions):
        assert value not in caplog.text


# ---------- Google 로그인 실패 사유 ----------


def assert_reason(caplog, fake_google, fake_supabase, reason: str):
    rejected = [r.getMessage() for r in caplog.records if r.getMessage().startswith("google login rejected")]
    assert len(rejected) == 1 and f"reason={reason} " in rejected[0], rejected
    secrets = [*EMAILS.values(), "stranger@gmail.com", "test-secret", "test-service", *fake_supabase.users]
    secrets += [str(fake_google.claims.get("nonce") or "test-secret")]
    secrets += [sent["code_verifier"] for sent in fake_google.requests]
    for value in secrets:
        assert value not in caplog.text


@pytest.mark.parametrize(("claims", "reason"), [
    ({"iss": "https://evil.test"}, "token_issuer"),
    ({"aud": "other"}, "token_audience"),
    ({"azp": "other"}, "token_audience"),
    ({"exp": 1}, "token_expired"),
    ({"iat": 99999999999}, "token_issued_at"),
    ({"nonce": "other-nonce"}, "token_nonce"),
    ({"sub": ""}, "token_subject"),
    ({"email_verified": False}, "google_email_unverified"),
    ({"email": "stranger@gmail.com"}, "not_registered"),
    ({"email": EMAILS["owner"]}, "staff_account"),
    ({"email": EMAILS["admin"]}, "staff_account"),
])
def test_google_token_and_account_reasons(supabase, google, caplog, claims, reason):  # noqa: F811
    assert finish(google, **claims).status_code in (401, 403)
    assert_reason(caplog, google, supabase, reason)


@pytest.mark.parametrize(("fields", "reason"), [
    ({"login_allowed": False}, "member_inactive"),
    ({"must_change_password": True}, "first_password_required"),
])
def test_google_member_state_reasons(supabase, google, caplog, fields, reason):  # noqa: F811
    supabase.profiles[member_id(supabase, "user")].update(fields)
    assert finish(google).status_code == 403
    assert_reason(caplog, google, supabase, reason)


def test_google_unconfirmed_member_reason(supabase, google, caplog):  # noqa: F811
    supabase.users[member_id(supabase, "user")]["email_confirmed_at"] = None
    assert finish(google).status_code == 403
    assert_reason(caplog, google, supabase, "member_email_unconfirmed")


def test_google_browser_check_reasons(supabase, google, caplog, monkeypatch):  # noqa: F811
    body = {"code": "code", "state": "x"}
    assert new_client().post("/auth/google/callback", json=body).status_code == 400
    assert_reason(caplog, google, supabase, "cookie_missing")
    caplog.clear()

    tampered = new_client()
    tampered.cookies.set("naebiseo_oauth", "a.b.c.1.bad")
    assert tampered.post("/auth/google/callback", json=body).status_code == 400
    assert_reason(caplog, google, supabase, "cookie_invalid")
    caplog.clear()

    assert finish(google, state="forged").status_code == 400
    assert_reason(caplog, google, supabase, "state_mismatch")
    caplog.clear()

    # 브라우저는 10분이 지난 쿠키를 스스로 버리므로(cookie_missing) 만료된 쿠키를 직접 보냅니다.
    client = new_client()
    query, now = start(client), time.time()
    headers = {"Cookie": f"naebiseo_oauth={client.cookies['naebiseo_oauth']}"}
    monkeypatch.setattr("facade.auth.service.google_login_service.time.time", lambda: now + 601)
    result = new_client().post("/auth/google/callback", json={"code": "code", "state": query["state"]}, headers=headers)
    assert result.status_code == 400
    assert_reason(caplog, google, supabase, "login_expired")


def replace_session_answer(supabase, monkeypatch, answer):  # noqa: F811
    route = supabase.handle
    monkeypatch.setattr(supabase, "handle", lambda request: (
        answer(route(request)) if "grant_type=id_token" in str(request.url) else route(request)
    ))


def test_google_and_supabase_rejections(supabase, google, caplog, monkeypatch):  # noqa: F811
    google.status = 400
    assert finish(google).status_code == 401
    assert "google token exchange rejected: status=400 code=invalid_grant" in caplog.text
    assert_reason(caplog, google, supabase, "code_exchange_failed")
    caplog.clear()

    google.status = 503
    assert finish(google).status_code == 502
    assert "google token server error: status=503" in caplog.text
    assert_reason(caplog, google, supabase, "service_error")
    caplog.clear()

    google.status = 200
    replace_session_answer(supabase, monkeypatch, lambda _: httpx.Response(
        400, json={"error_code": EMAILS["user"], "msg": f"Bad ID token for {EMAILS['user']}"}
    ))
    assert finish(google).status_code == 401
    # 코드 형식이 아닌 값과 설명 문구는 버립니다.
    assert "google login: session rejected status=400 code=unknown" in caplog.text
    assert_reason(caplog, google, supabase, "session_rejected")


def test_google_other_users_session_reason(supabase, google, caplog, monkeypatch):  # noqa: F811
    def swap(result: httpx.Response) -> httpx.Response:
        body = result.json()
        return httpx.Response(200, json={**body, "user": {**body["user"], "id": member_id(supabase, "owner")}})

    replace_session_answer(supabase, monkeypatch, swap)
    assert finish(google).status_code == 403
    assert_reason(caplog, google, supabase, "session_user_mismatch")


def test_google_success_logs_nothing_and_missing_settings_is_logged(supabase, google, caplog, monkeypatch):  # noqa: F811
    assert finish(google).status_code == 200
    assert "google" not in caplog.text.lower()
    for value in (EMAILS["user"], *supabase.sessions):
        assert value not in caplog.text
    monkeypatch.delenv("GOOGLE_OAUTH_CLIENT_SECRET")
    assert new_client().post("/auth/google/start", json={}).status_code == 503
    assert "google login is not configured" in caplog.text
