import sys
import uuid
from datetime import timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from spokes.member.test_member import (  # noqa: E402, F401  (supabase 는 pytest fixture)
    EMAILS,
    guest,
    login,
    member_id,
    new_client,
    supabase,
)
from spokes.office.service.presence_service import TTL_SECONDS  # noqa: E402

# OFFICE 실시간 접속 상태 검증: 인증된 heartbeat·만료 시간만으로 판단, 다중 기기, 로그아웃·브라우저 종료·연결 끊김.


@pytest.fixture
def office(supabase):
    supabase.profiles[member_id(supabase, "owner")]["character_key"] = "dog"
    supabase.profiles[member_id(supabase, "admin")]["character_key"] = "penguin"
    return supabase


def seats(client) -> dict[str, bool]:
    body = client.get("/office/presence").json()
    return {seat["character_key"]: seat["online"] for seat in body["seats"]}


def beat(client, connection: str):
    return client.post("/office/presence/heartbeat", json={"connection_id": connection})


def leave(client, connection: str):
    return client.post("/office/presence/leave", json={"connection_id": connection})


def age(fake, connection: str, seconds: int) -> None:
    fake.presence[connection]["last_seen_at"] -= timedelta(seconds=seconds)


class TestPresence:
    def test_initially_all_seats_are_empty(self, office):
        body = login(EMAILS["owner"]).get("/office/presence").json()
        assert body["available"] is True and body["ttl_seconds"] == TTL_SECONDS
        assert {s["character_key"]: s["online"] for s in body["seats"]} == {
            "dog": False, "penguin": False, "fennec_fox": False, "cat": False,
        }

    def test_login_heartbeat_then_logout_and_expiry(self, office):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        connection = str(uuid.uuid4())
        assert beat(owner, connection).status_code == 200
        # 다른 팀원 화면에도 반영됩니다.
        assert seats(admin)["dog"] is True and seats(admin)["penguin"] is False
        # 로그아웃 처리: 화면이 나가기를 보내면 즉시 공석
        assert leave(owner, connection).status_code == 200
        assert seats(admin)["dog"] is False
        # 나가기를 못 보낸 로그아웃: 이후 heartbeat 는 거부되고, 만료 시간이 지나면 공석
        assert beat(owner, connection).status_code == 200
        assert owner.post("/logout", json={}).status_code == 200
        assert beat(owner, connection).status_code == 401
        assert seats(admin)["dog"] is True
        age(office, connection, TTL_SECONDS + 1)
        assert seats(admin)["dog"] is False

    def test_browser_closed_or_connection_lost(self, office):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        connection = str(uuid.uuid4())
        beat(owner, connection)
        age(office, connection, TTL_SECONDS - 20)  # 아직 만료 전
        assert seats(admin)["dog"] is True
        age(office, connection, 21)  # 마지막 heartbeat 후 TTL 초과
        assert seats(admin)["dog"] is False
        # 다시 연결되면 heartbeat 로 곧바로 접속 중
        beat(owner, connection)
        assert seats(admin)["dog"] is True

    def test_multiple_devices(self, office):
        laptop, phone, admin = login(EMAILS["owner"]), login(EMAILS["owner"]), login(EMAILS["admin"])
        a, b = str(uuid.uuid4()), str(uuid.uuid4())
        beat(laptop, a)
        beat(phone, b)
        leave(laptop, a)
        assert seats(admin)["dog"] is True  # 휴대폰이 아직 활성
        age(office, b, TTL_SECONDS + 1)
        assert seats(admin)["dog"] is False
        beat(laptop, a)
        assert seats(admin)["dog"] is True

    def test_cannot_hijack_other_connection(self, office):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        owner_connection = str(uuid.uuid4())
        beat(owner, owner_connection)
        assert beat(admin, owner_connection).status_code == 200
        assert office.presence[owner_connection]["user_id"] == member_id(office, "owner")
        assert seats(admin)["penguin"] is False
        leave(admin, owner_connection)
        assert seats(admin)["dog"] is True

    def test_blocked_admin_goes_empty(self, office):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        connection = str(uuid.uuid4())
        beat(admin, connection)
        assert seats(owner)["penguin"] is True
        target = member_id(office, "admin")
        assert owner.post(f"/admin/members/{target}/login-access", json={"login_allowed": False}).status_code == 200
        assert seats(owner)["penguin"] is False
        assert beat(admin, connection).status_code == 401

    @pytest.mark.parametrize(("who", "status"), [("user", 403), ("guest", 401), ("anonymous", 401)])
    def test_only_owner_and_admin(self, office, who, status):
        client = {"guest": guest, "anonymous": new_client}.get(who, lambda: login(EMAILS["user"]))()
        assert client.get("/office/presence").status_code == status
        assert beat(client, str(uuid.uuid4())).status_code == status
        assert office.presence == {}

    def test_response_has_no_personal_data(self, office):
        owner = login(EMAILS["owner"])
        connection = str(uuid.uuid4())
        beat(owner, connection)
        result = owner.get("/office/presence")
        assert result.headers["cache-control"] == "no-store"
        for secret in [*EMAILS.values(), connection, member_id(office, "owner"), "last_seen", "127.0.0.1", "본명"]:
            assert secret not in result.text
        assert set(result.json()) == {"seats", "ttl_seconds", "poll_seconds", "available"}

    def test_invalid_connection_id(self, office):
        owner = login(EMAILS["owner"])
        assert beat(owner, "not-a-uuid").status_code == 422
        assert office.presence == {}

    def test_before_migration(self, office):
        office.missing_functions = {"office_presence_heartbeat", "office_presence_leave", "office_presence_seats"}
        owner = login(EMAILS["owner"])
        body = owner.get("/office/presence").json()
        assert body["available"] is False and not any(s["online"] for s in body["seats"])
        assert beat(owner, str(uuid.uuid4())).status_code == 503
