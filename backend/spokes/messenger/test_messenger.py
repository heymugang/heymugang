import base64
import sys
import uuid
from pathlib import Path

import httpx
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
from spokes.messenger.fake_messenger_db import FakeMessengerDb  # noqa: E402

# HEYMUGANG TEAM 메신저 검증: 실제 Main → Facade → Hub → Spoke 경로와 가짜 Supabase(메신저 DB 함수는 메모리 구현)로 실행합니다.
SECOND_ADMIN = "two@kwonsee.com"


@pytest.fixture
def db(supabase):
    supabase.profiles[member_id(supabase, "owner")].update(character_key="dog", display_name="무강")
    supabase.profiles[member_id(supabase, "admin")].update(character_key="penguin", display_name="펭귄")
    supabase.add_member(SECOND_ADMIN, PASSWORD, "admin", character_key="cat", display_name="고양이")
    fake = FakeMessengerDb(supabase.profiles)
    fake.install(supabase)
    return fake


def uid(fake_supabase, email: str) -> str:
    return next(key for key, user in fake_supabase.users.items() if user["email"] == email)


def boot(client) -> dict:
    result = client.get("/messenger/bootstrap")
    assert result.status_code == 200, result.text
    return result.json()


def keys(body: dict) -> dict[str, str]:
    return {member["display_name"]: member["member_key"] for member in body["members"]}


def team(body: dict) -> str:
    return next(room["room_id"] for room in body["rooms"] if room["kind"] == "team")


def send(client, room: str, text: str, client_id: str | None = None, **extra):
    payload = {"client_message_id": client_id or str(uuid.uuid4()), "body": text, **extra}
    return client.post(f"/messenger/rooms/{room}/messages", json=payload)


def sync(client, cursor: int, **params) -> dict:
    result = client.get("/messenger/sync", params={"cursor": cursor, **params})
    assert result.status_code == 200, result.text
    return result.json()


class TestAccess:
    @pytest.mark.parametrize(("who", "status"), [("user", 403), ("guest", 401), ("anonymous", 401)])
    def test_only_owner_and_admin(self, db, who, status):
        client = {"guest": guest, "anonymous": new_client}.get(who, lambda: login(EMAILS["user"]))()
        assert client.get("/messenger/bootstrap").status_code == status
        assert client.get("/messenger/sync", params={"cursor": 0}).status_code == status
        assert send(client, db.team_id, "hi").status_code == status
        assert client.post("/messenger/rooms/direct", json={"member_key": "x"}).status_code == status
        # Facade 에서 막혀 DB 함수까지 가지 않습니다.
        assert db.calls == [] and db.messages == {}

    def test_temporary_password_is_blocked(self, db, supabase):
        supabase.profiles[member_id(supabase, "admin")]["must_change_password"] = True
        client = new_client()
        assert client.post("/login", json={"email": EMAILS["admin"], "password": PASSWORD}).status_code == 200
        assert client.get("/messenger/bootstrap").status_code == 403
        assert db.calls == []

    def test_requires_frontend_origin(self, db):
        owner = login(EMAILS["owner"])
        assert owner.get("/messenger/bootstrap", headers={"Origin": "https://evil.example"}).status_code == 403

    def test_response_has_no_personal_data(self, db, supabase):
        owner = login(EMAILS["owner"])
        body = boot(owner)
        send(owner, team(body), "hello")
        texts = [owner.get("/messenger/bootstrap").text, owner.get("/messenger/sync", params={"cursor": 0}).text]
        for secret in [*EMAILS.values(), *supabase.profiles, "본명", "test-service"]:
            assert all(secret not in text for text in texts)
        assert owner.get("/messenger/bootstrap").headers["cache-control"] == "no-store"

    def test_before_migration(self, db, supabase):
        supabase.missing_functions = {"messenger_sync", "messenger_staff", "messenger_rooms_for"}
        assert login(EMAILS["owner"]).get("/messenger/bootstrap").status_code == 503


class TestChat:
    def test_owner_and_admin_chat_in_team_room(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        owner_boot, admin_boot = boot(owner), boot(admin)
        room = team(owner_boot)
        assert team(admin_boot) == room
        assert set(keys(owner_boot)) == {"무강", "펭귄", "고양이"}

        client_id = str(uuid.uuid4())
        first = send(owner, room, "  안녕하세요\n팀  ", client_id)
        assert first.status_code == 200, first.text
        message = first.json()
        assert message["body"] == "안녕하세요\n팀" and message["mine"] is True and message["sender_name"] == "무강"
        # 같은 client_message_id 로 다시 보내도 한 번만 저장됩니다(재전송·중복 클릭).
        assert send(owner, room, "안녕하세요\n팀", client_id).json()["message_id"] == message["message_id"]
        assert len(db.messages) == 1

        received = sync(admin, admin_boot["cursor"])
        assert [m["message_id"] for m in received["messages"]] == [message["message_id"]]
        got = received["messages"][0]
        assert got["mine"] is False and got["sender_character_key"] == "dog"
        changed = {r["room_id"]: r for r in received["rooms"]}
        assert changed[room]["unread_count"] == 1 and received["unread_total"] == 1
        assert changed[room]["last_message"]["preview"] == "안녕하세요\n팀"

    def test_sync_cursor_lag_and_no_duplicates_after_settle(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        cursor = boot(admin)["cursor"]
        boot(owner)
        message_id = send(owner, db.team_id, "one").json()["message_id"]
        first = sync(admin, cursor)
        # 최근 2초 안의 이벤트는 cursor 를 넘기지 않아 다음 동기화에서 한 번 더 옵니다(화면이 message_id 로 중복 제거).
        again = sync(admin, first["cursor"])
        assert message_id in [m["message_id"] for m in again["messages"]]
        db.advance(3)
        settled = sync(admin, again["cursor"])
        later = sync(admin, settled["cursor"])
        assert later["messages"] == [] and later["rooms"] == []
        assert later["cursor"] >= first["cursor"]

    def test_reconnect_reset_and_missed_messages(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        cursor = boot(admin)["cursor"]
        boot(owner)
        # 관리자 연결이 끊긴 동안 보낸 메시지
        ids = [send(owner, db.team_id, f"missed {i}").json()["message_id"] for i in range(3)]
        db.advance(30)
        back = sync(admin, cursor)
        assert [m["message_id"] for m in back["messages"]] == ids
        # 저장된 위치를 알 수 없으면(서버 기록 정리 후 등) 처음부터 다시 받으라고 알립니다.
        assert sync(admin, 10**9)["reset"] is True

    def test_infinite_scroll(self, db):
        owner = login(EMAILS["owner"])
        boot(owner)
        ids = [send(owner, db.team_id, f"m{i}").json()["message_id"] for i in range(7)]
        page = owner.get(f"/messenger/rooms/{db.team_id}/messages", params={"limit": 3}).json()
        assert [m["message_id"] for m in page["messages"]] == ids[-3:] and page["has_more"] is True
        older = owner.get(
            f"/messenger/rooms/{db.team_id}/messages", params={"limit": 5, "before": ids[-3]}
        ).json()
        assert [m["message_id"] for m in older["messages"]] == ids[:4] and older["has_more"] is False

    def test_reply_edit_delete_only_own(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        boot(owner), boot(admin)
        original = send(owner, db.team_id, "원본").json()
        reply = send(admin, db.team_id, "답장", reply_to_id=original["message_id"]).json()
        assert reply["reply_to"] == {
            "message_id": original["message_id"], "visible": True, "sender_name": "무강", "preview": "원본", "deleted": False,
        }
        path = f"/messenger/messages/{original['message_id']}"
        assert admin.post(f"{path}/edit", json={"body": "남의 글"}).status_code == 403
        assert admin.post(f"{path}/delete", json={}).status_code == 403
        edited = owner.post(f"{path}/edit", json={"body": "수정본"}).json()
        assert edited["body"] == "수정본" and edited["edited_at"]
        deleted = owner.post(f"{path}/delete", json={}).json()
        assert deleted["deleted"] is True and deleted["body"] == ""
        assert owner.post(f"{path}/edit", json={"body": "다시"}).status_code == 422
        page = admin.get(f"/messenger/rooms/{db.team_id}/messages").json()["messages"]
        assert page[-1]["reply_to"]["deleted"] is True and page[-1]["reply_to"]["preview"] == ""

    def test_reactions_toggle_and_realtime(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        boot(owner)
        cursor = boot(admin)["cursor"]
        message_id = send(admin, db.team_id, "회의 10시").json()["message_id"]
        url = f"/messenger/messages/{message_id}/reactions"
        heart = owner.post(url, json={"reaction": "heart"}).json()["reactions"]
        assert heart == [{
            "reaction": "heart", "count": 1, "member_keys": [heart[0]["member_keys"][0]],
            "member_names": ["무강"], "reacted_by_me": True,
        }]
        admin.post(url, json={"reaction": "heart"})
        admin.post(url, json={"reaction": "question"})
        seen = sync(admin, cursor)["messages"][-1]["reactions"]
        assert [(r["reaction"], r["count"], r["reacted_by_me"]) for r in seen] == [("heart", 2, True), ("question", 1, True)]
        # 같은 반응을 다시 누르면 취소
        again = owner.post(url, json={"reaction": "heart"}).json()["reactions"]
        assert [(r["reaction"], r["count"], r["reacted_by_me"]) for r in again] == [("heart", 1, False), ("question", 1, False)]
        assert owner.post(url, json={"reaction": "fire"}).status_code == 422

    def test_read_states_in_realtime(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        owner_cursor = boot(owner)["cursor"]
        boot(admin)
        message_id = send(owner, db.team_id, "읽어 주세요").json()["message_id"]
        assert admin.post(f"/messenger/rooms/{db.team_id}/read", json={"message_id": message_id}).json() == {"ok": True}
        # 이미 더 뒤까지 읽었으면 뒤로 돌아가지 않습니다.
        admin.post(f"/messenger/rooms/{db.team_id}/read", json={"message_id": 1})
        update = sync(owner, owner_cursor)
        admin_key = keys(boot(owner))["펭귄"]
        assert {"room_id": db.team_id, "member_key": admin_key, "last_read_message_id": message_id} in update["reads"]
        states = owner.get(f"/messenger/rooms/{db.team_id}/reads").json()
        assert {s["member_key"]: s["last_read_message_id"] for s in states}[admin_key] == message_id
        assert team_room(boot(admin))["unread_count"] == 0

    def test_typing_indicator(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        boot(owner)
        cursor = boot(admin)["cursor"]
        assert owner.post(f"/messenger/rooms/{db.team_id}/typing", json={}).json() == {"ok": True}
        typing = sync(admin, cursor)["typing"]
        assert typing == [{"room_id": db.team_id, "member_key": keys(boot(admin))["무강"]}]
        assert sync(owner, cursor)["typing"] == []
        db.advance(7)
        assert sync(admin, cursor)["typing"] == []

    def test_settings_pin_and_mute(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        boot(owner), boot(admin)
        room = owner.post(f"/messenger/rooms/{db.team_id}/settings", json={"muted": True}).json()
        assert room["muted"] is True and room["pinned"] is False
        room = owner.post(f"/messenger/rooms/{db.team_id}/settings", json={"pinned": True}).json()
        assert room["muted"] is True and room["pinned"] is True
        send(admin, db.team_id, "알림 꺼진 방")
        body = boot(owner)
        assert team_room(body)["unread_count"] == 1 and body["unread_total"] == 0

    def test_presence_in_members(self, db, supabase):
        owner = login(EMAILS["owner"])
        boot(owner)
        owner.post("/office/presence/heartbeat", json={"connection_id": str(uuid.uuid4())})
        members = {m["display_name"]: m["online"] for m in sync(owner, 0, presence="true")["members"]}
        assert members == {"무강": True, "펭귄": False, "고양이": False}
        assert sync(owner, 0)["members"] is None

    @pytest.mark.parametrize(
        ("path", "payload"),
        [
            ("/messenger/rooms/not-a-uuid/messages", {"client_message_id": str(uuid.uuid4()), "body": "x"}),
            ("/messenger/rooms/{team}/messages", {"client_message_id": "bad", "body": "x"}),
            ("/messenger/rooms/{team}/messages", {"client_message_id": str(uuid.uuid4()), "body": "x" * 4001}),
            ("/messenger/rooms/{team}/messages", {"client_message_id": str(uuid.uuid4()), "body": "   "}),
            ("/messenger/rooms/{team}/messages", {"client_message_id": str(uuid.uuid4()), "body": "x", "sender": "y"}),
            ("/messenger/rooms/group", {"name": "", "member_keys": ["a"]}),
            ("/messenger/rooms/group", {"name": "x" * 41, "member_keys": ["a"]}),
        ],
    )
    def test_invalid_input(self, db, path, payload):
        owner = login(EMAILS["owner"])
        boot(owner)
        assert owner.post(path.format(team=db.team_id), json=payload).status_code == 422
        assert db.messages == {}


def team_room(body: dict) -> dict:
    return next(room for room in body["rooms"] if room["kind"] == "team")


class TestRooms:
    def test_direct_room_is_unique_and_private(self, db, supabase):
        owner, admin, other = login(EMAILS["owner"]), login(EMAILS["admin"]), login(SECOND_ADMIN)
        member_keys = keys(boot(owner))
        boot(admin), boot(other)
        first = admin.post("/messenger/rooms/direct", json={"member_key": member_keys["무강"]}).json()
        again = owner.post("/messenger/rooms/direct", json={"member_key": member_keys["펭귄"]}).json()
        assert first["room_id"] == again["room_id"] and first["kind"] == "direct"
        # 1:1 방 이름은 상대 이름
        assert first["name"] == "무강" and again["name"] == "펭귄"
        assert owner.post("/messenger/rooms/direct", json={"member_key": member_keys["무강"]}).status_code == 422
        assert owner.post("/messenger/rooms/direct", json={"member_key": "unknown"}).status_code == 422

        cursor = 0
        secret = send(admin, first["room_id"], "둘만의 이야기").json()
        # 참여하지 않은 팀원(OWNER 포함 누구든)은 볼 수 없습니다.
        assert other.get(f"/messenger/rooms/{first['room_id']}/messages").status_code == 404
        assert send(other, first["room_id"], "끼어들기").status_code == 404
        assert other.post(f"/messenger/messages/{secret['message_id']}/reactions", json={"reaction": "heart"}).status_code == 404
        assert other.post(f"/messenger/rooms/{first['room_id']}/read", json={"message_id": 1}).status_code == 404
        leaked = sync(other, cursor)
        assert all(m["room_id"] != first["room_id"] for m in leaked["messages"])
        assert all(r["room_id"] != first["room_id"] for r in leaked["rooms"])
        assert first["room_id"] in {r["room_id"] for r in sync(owner, cursor)["rooms"]}

    def test_owner_cannot_read_rooms_without_membership(self, db):
        owner, admin, other = login(EMAILS["owner"]), login(EMAILS["admin"]), login(SECOND_ADMIN)
        member_keys = keys(boot(admin))
        boot(other)
        room = admin.post("/messenger/rooms/direct", json={"member_key": member_keys["고양이"]}).json()
        send(admin, room["room_id"], "관리자끼리")
        assert owner.get(f"/messenger/rooms/{room['room_id']}/messages").status_code == 404
        assert room["room_id"] not in {r["room_id"] for r in boot(owner)["rooms"]}

    def test_group_create_rename_invite_leave(self, db):
        owner, admin, other = login(EMAILS["owner"]), login(EMAILS["admin"]), login(SECOND_ADMIN)
        member_keys = keys(boot(admin))
        boot(owner), boot(other)
        group = admin.post("/messenger/rooms/group", json={"name": " 디자인 ", "member_keys": [member_keys["고양이"]]}).json()
        assert group["kind"] == "group" and group["name"] == "디자인" and len(group["member_keys"]) == 2
        before = send(admin, group["room_id"], "초대 전 이야기").json()
        renamed = other.post(f"/messenger/rooms/{group['room_id']}/rename", json={"name": "디자인 팀"}).json()
        assert renamed["name"] == "디자인 팀"
        assert owner.get(f"/messenger/rooms/{group['room_id']}/messages").status_code == 404
        invited = other.post(f"/messenger/rooms/{group['room_id']}/invite", json={"member_keys": [member_keys["무강"]]}).json()
        assert len(invited["member_keys"]) == 3
        # 초대된 사람은 초대 시각 이후 메시지만 봅니다.
        after = send(admin, group["room_id"], "초대 후 이야기").json()
        seen = [m["message_id"] for m in owner.get(f"/messenger/rooms/{group['room_id']}/messages").json()["messages"]]
        assert seen == [after["message_id"]] and before["message_id"] not in seen
        reply = send(owner, group["room_id"], "못 본 글에 답장", reply_to_id=before["message_id"])
        assert reply.status_code == 422

        assert other.post(f"/messenger/rooms/{group['room_id']}/leave", json={}).json() == {"ok": True}
        assert other.get(f"/messenger/rooms/{group['room_id']}/messages").status_code == 404
        assert group["room_id"] not in {r["room_id"] for r in boot(other)["rooms"]}
        remaining = next(r for r in boot(admin)["rooms"] if r["room_id"] == group["room_id"])
        assert len(remaining["member_keys"]) == 2
        # 다시 초대되면 다시 초대된 시각부터 봅니다.
        admin.post(f"/messenger/rooms/{group['room_id']}/invite", json={"member_keys": [member_keys["고양이"]]})
        assert other.get(f"/messenger/rooms/{group['room_id']}/messages").json()["messages"] == []
        # 전체 팀 방·1:1 방은 나가거나 이름을 바꿀 수 없습니다.
        assert admin.post(f"/messenger/rooms/{db.team_id}/leave", json={}).status_code == 422
        assert admin.post(f"/messenger/rooms/{db.team_id}/rename", json={"name": "x"}).status_code == 422

    def test_group_needs_staff_members(self, db, supabase):
        owner = login(EMAILS["owner"])
        boot(owner)
        result = owner.post("/messenger/rooms/group", json={"name": "혼자", "member_keys": [keys(boot(owner))["무강"]]})
        assert result.status_code == 422


def page_ids(client, room: str) -> list[int]:
    result = client.get(f"/messenger/rooms/{room}/messages")
    assert result.status_code == 200, result.text
    return [m["message_id"] for m in result.json()["messages"]]


def set_role(owner, supabase, target: str, role: str) -> None:
    assert owner.post(f"/admin/members/{target}/role", json={"role": role}).status_code == 200
    # 역할 변경 트리거(messenger_profile_role)는 다음 메신저 DB 호출 때 반영됩니다(가짜 DB).
    boot(owner)


class TestMembership:
    def test_existing_staff_are_team_members_from_service_start(self, db, supabase):
        owner = login(EMAILS["owner"])
        body = boot(owner)
        # 메신저를 한 번도 열지 않은 팀원도 처음부터 전체 팀 방 구성원
        assert len(team_room(body)["member_keys"]) == 3
        first = send(owner, db.team_id, "서비스 시작 공지").json()
        other = login(SECOND_ADMIN)
        assert page_ids(other, db.team_id) == [first["message_id"]]
        assert team_room(boot(other))["unread_count"] == 1
        assert team_room(boot(other))["joined_at"] == db.started_at.isoformat().replace("+00:00", "Z")

    def test_temporary_password_staff_is_member_but_blocked_until_changed(self, db, supabase):
        supabase.add_member("temp@kwonsee.com", PASSWORD, "admin", display_name="임시", must_change_password=True)
        fresh = FakeMessengerDb(supabase.profiles)
        fresh.install(supabase)
        temp = uid(supabase, "temp@kwonsee.com")
        assert (fresh.team_id, temp) in fresh.members
        owner = login(EMAILS["owner"])
        message = send(owner, fresh.team_id, "임시 비밀번호 동안의 공지").json()
        # 비밀번호를 바꾸면(일시 차단 해제) 서비스 시작부터의 기록을 그대로 봅니다.
        supabase.profiles[temp]["must_change_password"] = False
        assert page_ids(login("temp@kwonsee.com"), fresh.team_id) == [message["message_id"]]

    def test_new_staff_sees_only_history_after_joining(self, db, supabase):
        owner = login(EMAILS["owner"])
        boot(owner)
        send(owner, db.team_id, "새 팀원이 오기 전")
        supabase.add_member("new@kwonsee.com", PASSWORD, "admin", display_name="새팀원")
        boot(owner)
        newcomer = login("new@kwonsee.com")
        body = boot(newcomer)
        assert team_room(body)["unread_count"] == 0 and team_room(body)["last_message"] is None
        assert page_ids(newcomer, db.team_id) == []
        assert owner.get("/messenger/search", params={"q": "오기 전"}).json()["messages"]
        assert newcomer.get("/messenger/search", params={"q": "오기 전"}).json()["messages"] == []
        later = send(owner, db.team_id, "환영해요").json()
        assert page_ids(newcomer, db.team_id) == [later["message_id"]]

    def test_promoted_user_joins_now(self, db, supabase):
        owner = login(EMAILS["owner"])
        boot(owner)
        send(owner, db.team_id, "승격 전")
        set_role(owner, supabase, member_id(supabase, "user"), "admin")
        promoted = login(EMAILS["user"])
        assert page_ids(promoted, db.team_id) == []

    def test_revoke_then_regrant_hides_old_and_gap_history(self, db, supabase):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        member_keys = keys(boot(owner))
        boot(admin)
        target = member_id(supabase, "admin")
        old_team = send(owner, db.team_id, "해제 전 팀 공지").json()
        direct = owner.post("/messenger/rooms/direct", json={"member_key": member_keys["펭귄"]}).json()
        old_direct = send(owner, direct["room_id"], "해제 전 1:1").json()
        group = owner.post("/messenger/rooms/group", json={"name": "비밀", "member_keys": [member_keys["펭귄"]]}).json()
        send(owner, group["room_id"], "해제 전 그룹")

        set_role(owner, supabase, target, "user")
        gap = send(owner, db.team_id, "해제 기간 중 공지").json()
        send(owner, direct["room_id"], "해제 기간 중 1:1")
        set_role(owner, supabase, target, "admin")

        back = login(EMAILS["admin"])
        body = boot(back)
        # 전체 팀 방은 다시 부여된 시각부터, 그룹 방은 다시 초대받기 전까지 없음
        assert [r["kind"] for r in body["rooms"]] == ["team"]
        assert page_ids(back, db.team_id) == []
        for message in (old_team, gap, old_direct):
            assert back.post(f"/messenger/messages/{message['message_id']}/reactions", json={"reaction": "heart"}).status_code == 404
        assert back.get(f"/messenger/rooms/{group['room_id']}/messages").status_code == 404
        assert back.get("/messenger/search", params={"q": "해제"}).json()["messages"] == []
        # 1:1 방을 다시 열어도 예전 대화는 보이지 않습니다.
        again = back.post("/messenger/rooms/direct", json={"member_key": keys(body)["무강"]}).json()
        assert again["room_id"] == direct["room_id"] and page_ids(back, direct["room_id"]) == []
        fresh = send(owner, direct["room_id"], "다시 반가워요").json()
        assert page_ids(back, direct["room_id"]) == [fresh["message_id"]]

    def test_temporary_block_keeps_history(self, db, supabase):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        boot(owner), boot(admin)
        message = send(owner, db.team_id, "차단 전").json()
        target = member_id(supabase, "admin")
        assert owner.post(f"/admin/members/{target}/login-access", json={"login_allowed": False}).status_code == 200
        boot(owner)
        assert owner.post(f"/admin/members/{target}/login-access", json={"login_allowed": True}).status_code == 200
        assert page_ids(login(EMAILS["admin"]), db.team_id) == [message["message_id"]]

    def test_revoked_admin_loses_access_but_messages_remain(self, db, supabase):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        boot(owner), boot(admin)
        message_id = send(admin, db.team_id, "강등 전 메시지").json()["message_id"]
        target = member_id(supabase, "admin")
        assert owner.post(f"/admin/members/{target}/role", json={"role": "user"}).status_code == 200
        assert admin.get("/messenger/bootstrap").status_code == 403
        assert send(admin, db.team_id, "강등 후").status_code == 403
        body = boot(owner)
        assert "펭귄" not in keys(body) and len(team_room(body)["member_keys"]) == 2
        kept = owner.get(f"/messenger/rooms/{db.team_id}/messages").json()["messages"]
        assert [(m["message_id"], m["sender_name"]) for m in kept] == [(message_id, "펭귄")]
        # 강등된 회원과는 1:1 방을 새로 만들 수 없습니다.
        assert owner.post("/messenger/rooms/direct", json={"member_key": "x" * 24}).status_code == 422

    def test_blocked_login_is_disconnected(self, db, supabase):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        boot(owner)
        cursor = boot(admin)["cursor"]
        target = member_id(supabase, "admin")
        assert owner.post(f"/admin/members/{target}/login-access", json={"login_allowed": False}).status_code == 200
        assert admin.get("/messenger/sync", params={"cursor": cursor}).status_code == 401

    def test_db_rejects_even_if_facade_is_bypassed_v2(self, db, supabase):
        user = member_id(supabase, "user")
        calls = {
            "search": {"member": user, "search_text": "x", "room": None, "max_rows": 10},
            "attachment": {"member": user, "attachment": str(uuid.uuid4())},
            "set_pin": {"member": user, "message": 1, "pin": True},
        }
        for function, body in calls.items():
            with pytest.raises(ValueError, match="not_staff"):
                getattr(db, f"rpc_messenger_{function}")(body)

    def test_db_rejects_even_if_facade_is_bypassed(self, db, supabase):
        user = member_id(supabase, "user")
        with pytest.raises(ValueError, match="not_staff"):
            db.rpc_messenger_rooms_for({"member": user})
        with pytest.raises(ValueError, match="not_member"):
            admin = member_id(supabase, "admin")
            room = db.rpc_messenger_open_direct({"member": member_id(supabase, "owner"), "other": uid(supabase, SECOND_ADMIN)})
            db.rpc_messenger_list_messages({"member": admin, "room": room, "before": None, "page_size": 10})


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def b64(content: bytes) -> str:
    return base64.b64encode(content).decode()


def attach(client, room: str, name: str, content: bytes, text: str = "", client_id: str | None = None):
    return send(client, room, text, client_id, attachment={"file_name": name, "content_base64": b64(content)})


class TestAttachments:
    def test_image_upload_preview_and_download(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        boot(owner)
        cursor = boot(admin)["cursor"]
        result = attach(owner, db.team_id, "screenshot", PNG)
        assert result.status_code == 200, result.text
        message = result.json()
        file = message["attachment"]
        # 붙여넣은 스크린샷처럼 이름이 비어도 내용 기준 확장자가 붙습니다(확장자 없는 경우).
        assert file["kind"] == "image" and file["content_type"] == "image/png" and file["size_bytes"] == len(PNG)
        assert message["body"] == ""
        stored = next(iter(db.objects))
        assert stored.startswith(f"{db.team_id}/") and stored.endswith(".png")
        changed = {r["room_id"]: r for r in sync(admin, cursor)["rooms"]}
        assert changed[db.team_id]["last_message"]["preview"].startswith("📎 ")

        download = admin.get(f"/messenger/attachments/{file['attachment_id']}")
        assert download.status_code == 200 and download.headers["cache-control"] == "no-store"
        assert download.json()["content_base64"] == b64(PNG) and download.json()["content_type"] == "image/png"

    def test_screenshot_paste_name_gets_extension(self, db):
        owner = login(EMAILS["owner"])
        boot(owner)
        file = attach(owner, db.team_id, "image", PNG).json()["attachment"]
        assert file["file_name"] == "image.png"

    @pytest.mark.parametrize(
        ("name", "content", "reason"),
        [
            ("page.html", b"<html><script>alert(1)</script></html>", "형식"),
            ("logo.svg", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "형식"),
            ("fake.png", b"MZ\x90\x00 not an image", "이미지"),
            ("tool.exe", b"MZ\x90\x00", "형식"),
            ("report.pdf", PNG, "형식"),
            ("notes.txt", b"\xff\xfe\x00binary", "형식"),
            ("empty.txt", b"", "빈 파일"),
        ],
    )
    def test_rejects_by_content(self, db, name, content, reason):
        owner = login(EMAILS["owner"])
        boot(owner)
        result = attach(owner, db.team_id, name, content)
        if not content:
            # 빈 base64 는 입력 검증(min_length)에서 막힙니다.
            assert result.status_code == 422
        else:
            assert result.status_code == 422 and reason in result.json()["detail"]
        assert db.objects == {} and db.messages == {}

    def test_size_limit_and_bad_base64(self, db):
        owner = login(EMAILS["owner"])
        boot(owner)
        big = b"a" * (3 * 1024 * 1024 + 1)
        assert attach(owner, db.team_id, "big.txt", big).status_code == 422
        bad = send(owner, db.team_id, "", attachment={"file_name": "a.txt", "content_base64": "!!!"})
        assert bad.status_code == 422
        exact = attach(owner, db.team_id, "max.txt", b"a" * (3 * 1024 * 1024))
        assert exact.status_code == 200, exact.text
        assert send(owner, db.team_id, "").status_code == 422

    def test_allowed_documents(self, db):
        owner = login(EMAILS["owner"])
        boot(owner)
        for name, content, kind in [
            ("보고서.pdf", b"%PDF-1.7\n...", "application/pdf"),
            ("표.xlsx", b"PK\x03\x04rest", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
            ("data.csv", "이름,값\n무강,1\n".encode(), "text/csv"),
        ]:
            result = attach(owner, db.team_id, name, content, text="파일")
            assert result.status_code == 200, result.text
            assert result.json()["attachment"]["content_type"] == kind
            assert result.json()["attachment"]["file_name"] == name

    def test_unsafe_file_name_is_cleaned(self, db):
        owner = login(EMAILS["owner"])
        boot(owner)
        file = attach(owner, db.team_id, "../../etc/<pass>.txt", b"hello").json()["attachment"]
        assert file["file_name"] == "_pass_.txt"
        assert all("etc" not in path and ".." not in path for path in db.objects)

    def test_resend_does_not_duplicate_file(self, db):
        owner = login(EMAILS["owner"])
        boot(owner)
        client_id = str(uuid.uuid4())
        first = attach(owner, db.team_id, "a.png", PNG, client_id=client_id).json()
        second = attach(owner, db.team_id, "a.png", PNG, client_id=client_id).json()
        assert first["message_id"] == second["message_id"]
        assert len(db.objects) == 1 and len(db.attachments) == 1

    def test_non_member_cannot_upload_or_download(self, db):
        owner, admin, other = login(EMAILS["owner"]), login(EMAILS["admin"]), login(SECOND_ADMIN)
        member_keys = keys(boot(owner))
        boot(admin), boot(other)
        room = owner.post("/messenger/rooms/direct", json={"member_key": member_keys["펭귄"]}).json()["room_id"]
        file = attach(owner, room, "secret.png", PNG).json()["attachment"]
        assert other.get(f"/messenger/attachments/{file['attachment_id']}").status_code == 404
        assert attach(other, room, "x.png", PNG).status_code == 404
        assert len(db.objects) == 1
        assert admin.get(f"/messenger/attachments/{file['attachment_id']}").status_code == 200
        assert owner.get(f"/messenger/attachments/{uuid.uuid4()}").status_code == 404
        assert owner.get("/messenger/attachments/not-a-uuid").status_code == 422

    def test_delete_removes_file(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        boot(owner), boot(admin)
        message = attach(owner, db.team_id, "a.png", PNG, text="그림").json()
        file_id = message["attachment"]["attachment_id"]
        deleted = owner.post(f"/messenger/messages/{message['message_id']}/delete", json={}).json()
        assert deleted["attachment"] is None and db.objects == {}
        assert admin.get(f"/messenger/attachments/{file_id}").status_code == 404

    def test_upload_failure_leaves_no_message(self, db, supabase):
        owner = login(EMAILS["owner"])
        boot(owner)
        original = db.storage

        def failing(request):
            if request.method == "POST":
                return httpx.Response(500)
            return original(request)

        db.storage = failing
        assert attach(owner, db.team_id, "a.png", PNG).status_code == 503
        assert db.messages == {}

    def test_reply_to_attachment_preview(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        boot(owner), boot(admin)
        image = attach(owner, db.team_id, "diagram_v2.png", PNG).json()
        reply = send(admin, db.team_id, "좋아요", reply_to_id=image["message_id"]).json()
        assert reply["reply_to"]["preview"] == "📎 diagram_v2.png"


class TestPins:
    def test_pin_notice_visible_to_members(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        boot(owner)
        cursor = boot(admin)["cursor"]
        message = send(owner, db.team_id, "금요일 회식 공지").json()
        pinned = admin.post(f"/messenger/messages/{message['message_id']}/pin", json={"pinned": True}).json()
        assert pinned["pinned"] is True
        update = sync(owner, cursor)
        pins = {r["room_id"]: r for r in update["rooms"]}[db.team_id]["pins"]
        assert [(p["message_id"], p["sender_name"], p["preview"], p["pinned_by_name"]) for p in pins] == [
            (message["message_id"], "무강", "금요일 회식 공지", "펭귄")
        ]
        # 다시 고정해도 하나, 해제하면 사라짐
        admin.post(f"/messenger/messages/{message['message_id']}/pin", json={"pinned": True})
        assert len(team_room(boot(owner))["pins"]) == 1
        unpinned = owner.post(f"/messenger/messages/{message['message_id']}/pin", json={"pinned": False}).json()
        assert unpinned["pinned"] is False and team_room(boot(owner))["pins"] == []

    def test_pin_limits_and_access(self, db):
        owner, admin, other = login(EMAILS["owner"]), login(EMAILS["admin"]), login(SECOND_ADMIN)
        member_keys = keys(boot(owner))
        boot(admin), boot(other)
        room = owner.post("/messenger/rooms/direct", json={"member_key": member_keys["펭귄"]}).json()["room_id"]
        secret = send(owner, room, "둘만").json()
        assert other.post(f"/messenger/messages/{secret['message_id']}/pin", json={"pinned": True}).status_code == 404
        ids = [send(owner, db.team_id, f"공지 {i}").json()["message_id"] for i in range(21)]
        for message_id in ids[:20]:
            assert owner.post(f"/messenger/messages/{message_id}/pin", json={"pinned": True}).status_code == 200
        assert owner.post(f"/messenger/messages/{ids[20]}/pin", json={"pinned": True}).status_code == 422
        # 삭제하면 고정도 풀립니다.
        owner.post(f"/messenger/messages/{ids[0]}/delete", json={})
        assert len(team_room(boot(owner))["pins"]) == 19
        assert owner.post(f"/messenger/messages/{ids[0]}/pin", json={"pinned": True}).status_code == 422

    def test_new_member_does_not_see_old_pins(self, db, supabase):
        owner = login(EMAILS["owner"])
        boot(owner)
        old = send(owner, db.team_id, "옛 공지").json()
        owner.post(f"/messenger/messages/{old['message_id']}/pin", json={"pinned": True})
        supabase.add_member("new@kwonsee.com", PASSWORD, "admin", display_name="새팀원")
        boot(owner)
        assert team_room(boot(login("new@kwonsee.com")))["pins"] == []


class TestMentions:
    def test_mention_badge_even_when_muted(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        member_keys = keys(boot(owner))
        boot(admin)
        admin.post(f"/messenger/rooms/{db.team_id}/settings", json={"muted": True})
        send(owner, db.team_id, "알림 꺼도 안 셈")
        mention = send(
            owner, db.team_id, "@펭귄 확인 부탁",
            mention_keys=[member_keys["펭귄"], member_keys["무강"], "unknown-key"],
        ).json()
        # 자기 자신·모르는 키는 빠집니다.
        assert [m["display_name"] for m in mention["mentions"]] == ["펭귄"] and mention["mentions_me"] is False
        body = boot(admin)
        room = team_room(body)
        assert room["unread_count"] == 2 and room["mention_count"] == 1 and body["unread_total"] == 1
        seen = admin.get(f"/messenger/rooms/{db.team_id}/messages").json()["messages"][-1]
        assert seen["mentions_me"] is True
        admin.post(f"/messenger/rooms/{db.team_id}/read", json={"message_id": mention["message_id"]})
        assert team_room(boot(admin))["mention_count"] == 0

    def test_mention_only_room_members(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        member_keys = keys(boot(owner))
        boot(admin)
        room = owner.post("/messenger/rooms/direct", json={"member_key": member_keys["펭귄"]}).json()["room_id"]
        message = send(owner, room, "@고양이 몰래", mention_keys=[member_keys["고양이"], member_keys["펭귄"]]).json()
        assert [m["display_name"] for m in message["mentions"]] == ["펭귄"]

    def test_edit_updates_mentions_and_notifies(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        member_keys = keys(boot(owner))
        cursor = boot(admin)["cursor"]
        message = send(owner, db.team_id, "@펭귄 안녕").json()
        assert message["mentions"] == []
        db.advance(3)
        cursor = sync(admin, cursor)["cursor"]
        edited = owner.post(
            f"/messenger/messages/{message['message_id']}/edit",
            json={"body": "@펭귄 안녕", "mention_keys": [member_keys["펭귄"]]},
        ).json()
        assert [m["display_name"] for m in edited["mentions"]] == ["펭귄"] and edited["edited_at"]
        assert message["message_id"] in [m["message_id"] for m in sync(admin, cursor)["messages"]]


class TestSearch:
    def test_search_body_and_file_names(self, db):
        owner, admin = login(EMAILS["owner"]), login(EMAILS["admin"])
        member_keys = keys(boot(owner))
        boot(admin)
        a = send(owner, db.team_id, "Release 노트 정리").json()
        b = attach(owner, db.team_id, "release_plan.pdf", b"%PDF-1.4").json()
        send(owner, db.team_id, "무관한 글")
        direct = owner.post("/messenger/rooms/direct", json={"member_key": member_keys["고양이"]}).json()["room_id"]
        c = send(owner, direct, "release 비밀").json()
        found = admin.get("/messenger/search", params={"q": "RELEASE"}).json()
        # 최신순, 볼 수 없는 1:1 방 제외, 대소문자 무시
        assert [m["message_id"] for m in found["messages"]] == [b["message_id"], a["message_id"]]
        mine = owner.get("/messenger/search", params={"q": "release", "room_id": direct}).json()
        assert [m["message_id"] for m in mine["messages"]] == [c["message_id"]]
        assert admin.get("/messenger/search", params={"q": "release", "room_id": direct}).status_code == 404

    def test_search_wildcards_are_literal_and_deleted_hidden(self, db):
        owner = login(EMAILS["owner"])
        boot(owner)
        send(owner, db.team_id, "진행률 50% 달성")
        send(owner, db.team_id, "5000 달성")
        gone = send(owner, db.team_id, "지울 50% 글").json()
        owner.post(f"/messenger/messages/{gone['message_id']}/delete", json={})
        assert len(owner.get("/messenger/search", params={"q": "50%"}).json()["messages"]) == 1
        assert owner.get("/messenger/search", params={"q": "_"}).json()["messages"] == []
        assert owner.get("/messenger/search", params={"q": ""}).status_code == 422
        assert owner.get("/messenger/search", params={"q": "   "}).status_code == 422
        assert owner.get("/messenger/search", params={"q": "x" * 101}).status_code == 422
