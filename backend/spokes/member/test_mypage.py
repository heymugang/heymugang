import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from spokes.member.test_member import (  # noqa: E402, F401  (supabase 는 pytest fixture)
    EMAILS,
    PASSWORD,
    guest,
    login,
    member_id,
    new_client,
    supabase,
)

# 마이페이지 검증: 본인 정보·이용 내역만, 본명·다른 회원 정보 없음, 게스트·비로그인 차단.
FIELDS = {
    "email", "display_name", "role", "character_key", "created_at", "last_sign_in_at",
    "usage_available", "services", "recent_activities",
}


def use_chat(client, times: int) -> None:
    client.post("/visit", json={"path": "/chat"})
    for _ in range(times):
        assert client.post("/chat", json={"question": "한국의 수도는 어디야?"}).status_code == 200


class TestMypage:
    @pytest.mark.parametrize("role", ["owner", "admin", "user"])
    def test_each_role_sees_only_self(self, supabase, role):
        client = login(EMAILS[role])
        result = client.get("/mypage")
        assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
        body = result.json()
        assert set(body) == FIELDS
        assert body["email"] == EMAILS[role] and body["role"] == role
        assert body["created_at"] and body["last_sign_in_at"]
        # 본명·내부 ID·다른 회원 이메일은 없습니다.
        assert "본명" not in result.text and member_id(supabase, role) not in result.text
        assert all(email not in result.text for key, email in EMAILS.items() if key != role)

    @pytest.mark.parametrize(("who", "status"), [("guest", 401), ("anonymous", 401)])
    def test_guest_and_anonymous_are_blocked(self, supabase, who, status):
        client = guest() if who == "guest" else new_client()
        assert client.get("/mypage").status_code == status

    def test_temporary_password_member_is_blocked(self, supabase):
        supabase.profiles[member_id(supabase, "user")]["must_change_password"] = True
        assert login(EMAILS["user"]).get("/mypage").status_code == 403

    def test_usage_is_own_only(self, supabase):
        user, admin = login(EMAILS["user"]), login(EMAILS["admin"])
        use_chat(user, 2)
        use_chat(admin, 5)
        body = user.get("/mypage").json()
        chat = next(item for item in body["services"] if item["service"] == "chat")
        assert body["usage_available"] is True
        assert chat["use_count"] == 2 and chat["view_count"] >= 1 and chat["last_used_at"]
        assert [s["service"] for s in body["services"]] == ["chat", "titanic", "saju", "cctv", "feature"]
        assert {a["activity_type"] for a in body["recent_activities"]} <= {"service_use", "login"}
        admin_chat = next(i for i in admin.get("/mypage").json()["services"] if i["service"] == "chat")
        assert admin_chat["use_count"] == 5

    def test_other_member_cannot_be_selected(self, supabase):
        user = login(EMAILS["user"])
        other = member_id(supabase, "owner")
        assert user.get(f"/mypage?user_id={other}").json()["email"] == EMAILS["user"]
        assert user.get(f"/mypage/{other}").status_code in (404, 405)

    def test_usage_unavailable_before_activity_table(self, supabase):
        supabase.missing_tables = {"activity_logs"}
        body = login(EMAILS["user"]).get("/mypage").json()
        assert body["usage_available"] is False and all(s["use_count"] == 0 for s in body["services"])

    def test_password_change_still_works(self, supabase):
        client = login(EMAILS["user"])
        body = {"current_password": PASSWORD, "new_password": "Changed-pass-9"}
        assert client.post("/auth/password", json=body).status_code == 200
        assert client.get("/mypage").status_code == 200
