import base64
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx


class FakeSupabase:
    """테스트 전용: Supabase Auth·REST 를 메모리로 흉내 냅니다(운영 코드에서 import 하지 않음, 실제 서버에 접속하지 않음).

    DB 함수의 규칙은 backend/migrations/20261222_member_rbac.sql·20261223_login_attempt_limit.sql·
    20261224_member_invitations.sql 과 같게 유지합니다.
    """

    def __init__(self):
        self.users: dict[str, dict[str, Any]] = {}
        self.profiles: dict[str, dict[str, Any]] = {}
        self.sessions: dict[str, str] = {}
        self.failures: list[str] = []
        self.audit: list[tuple[str, str]] = []
        self.invitations: list[dict[str, Any]] = []
        self.activities: list[dict[str, Any]] = []
        # office_presence: connection_id → {"user_id", "last_seen_at"(datetime)}
        self.presence: dict[str, dict[str, Any]] = {}
        # 아직 적용하지 않은 마이그레이션의 DB 함수 이름(호출하면 PostgREST 처럼 404)
        self.missing_functions: set[str] = set()
        # 아직 만들지 않은 테이블 이름(조회하면 PostgREST 처럼 404 PGRST205)
        self.missing_tables: set[str] = set()

    def add_user(self, email: str, password: str) -> str:
        user_id = str(uuid.uuid4())
        self.users[user_id] = {
            "id": user_id, "email": email, "password": password,
            "email_confirmed_at": "2026-12-22T15:38:26+00:00",
            "created_at": "2026-12-22T15:38:26+00:00", "last_sign_in_at": None,
        }
        return user_id

    def add_member(self, email: str, password: str, role: str, **fields: Any) -> str:
        user_id = self.add_user(email, password)
        self.profiles[user_id] = {
            "user_id": user_id, "role": role, "real_name": f"{role} 본명", "team_name": None,
            "display_name": email.split("@")[1].split(".")[0].capitalize(), "character_key": None,
            "login_allowed": True, "must_change_password": False, **fields,
        }
        return user_id

    @staticmethod
    def _public(user: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in user.items() if key != "password"}

    def handle(self, request: httpx.Request) -> httpx.Response:
        path, method = request.url.path, request.method
        body = json.loads(request.content) if request.content else {}
        if path.startswith("/rest/v1/rpc/"):
            return self._rpc(path.rsplit("/", 1)[1], body)
        if path.removeprefix("/rest/v1/") in self.missing_tables:
            return httpx.Response(404, json={"code": "PGRST205"})
        if path == "/rest/v1/member_invitations":
            params = request.url.params
            rows = [
                {key: value for key, value in row.items() if key != "token_hash"}
                for row in reversed(self.invitations)
                if all(
                    str(row[column]) == params[column].removeprefix("eq.")
                    for column in ("user_id", "token_hash") if column in params
                )
            ]
            return httpx.Response(200, json=rows[: int(params.get("limit", len(rows) or 1))])
        if path == "/rest/v1/activity_logs" and method == "GET":
            params = request.url.params
            actor = params.get("actor_key", "").removeprefix("eq.")
            kinds = params.get("activity_type", "").removeprefix("in.(").removesuffix(")").split(",")
            rows = sorted(
                (
                    {k: row[k] for k in ("service", "activity_type", "occurred_at")}
                    for row in self.activities if row["actor_key"] == actor and row["activity_type"] in kinds
                ),
                key=lambda row: row["occurred_at"], reverse=True,
            )
            return httpx.Response(200, json=rows[: int(params.get("limit", len(rows) or 1))])
        if path == "/rest/v1/activity_logs":
            payload = body if isinstance(body, list) else [body]
            now = datetime.now(timezone.utc).isoformat()
            self.activities += [{**row, "occurred_at": row.get("occurred_at", now)} for row in payload]
            return httpx.Response(201)
        if path == "/rest/v1/member_profiles":
            user_id = request.url.params.get("user_id", "").removeprefix("eq.")
            rows = [row for key, row in self.profiles.items() if not user_id or key == user_id]
            return httpx.Response(200, json=rows)
        if path == "/rest/v1/daily_visits":
            return httpx.Response(200, json=[])
        if path.startswith("/rest/v1/"):
            return httpx.Response(200 if method == "GET" else 201, json=[])
        return self._auth(method, path.removeprefix("/auth/v1/"), request, body)

    def _auth(self, method: str, path: str, request: httpx.Request, body: dict[str, Any]) -> httpx.Response:
        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        if path == "token" and request.url.params.get("grant_type") == "id_token":
            # 실제 Supabase 처럼 같은 이메일이 없으면 계정을 만듭니다(백엔드가 미리 막는지 확인하기 위함).
            payload = body["id_token"].split(".")[1]
            claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
            if claims["nonce"] != hashlib.sha256(body["nonce"].encode()).hexdigest():
                return httpx.Response(400, json={"error_code": "bad_jwt"})
            email = claims["email"].lower()
            user_id = next((key for key, user in self.users.items() if user["email"] == email), None)
            user_id = user_id or self.add_user(email, uuid.uuid4().hex)
            token = uuid.uuid4().hex
            self.sessions[token] = user_id
            return httpx.Response(
                200, json={"access_token": token, "expires_in": 3600, "user": self._public(self.users[user_id])}
            )
        if path == "token":
            for user in self.users.values():
                if user["email"] == body["email"] and user["password"] == body["password"]:
                    user["last_sign_in_at"] = self._now().isoformat()
                    token = uuid.uuid4().hex
                    self.sessions[token] = user["id"]
                    return httpx.Response(
                        200, json={"access_token": token, "expires_in": 3600, "user": self._public(user)}
                    )
            return httpx.Response(400, json={"error_code": "invalid_credentials"})
        if path == "user":
            if token not in self.sessions:
                return httpx.Response(403, json={})
            user = self.users[self.sessions[token]]
            if method == "PUT":
                if body.get("current_password") != user["password"]:
                    return httpx.Response(400, json={"error_code": "current_password_mismatch"})
                user["password"] = body["password"]
            return httpx.Response(200, json=self._public(user))
        if path == "logout":
            user_id = self.sessions.get(token)
            scope = request.url.params.get("scope")
            self.sessions = {
                key: value for key, value in self.sessions.items()
                if value != user_id or (scope == "local" and key != token) or (scope == "others" and key == token)
            }
            return httpx.Response(204)
        if path == "admin/users" and method == "GET":
            return httpx.Response(200, json={"users": [self._public(u) for u in self.users.values()], "total": len(self.users)})
        if path == "admin/users":
            if any(user["email"] == body["email"] for user in self.users.values()):
                return httpx.Response(422, json={"error_code": "email_exists"})
            return httpx.Response(200, json={"id": self.add_user(body["email"], body["password"])})
        if path.startswith("admin/users/"):
            user = self.users.get(path.rsplit("/", 1)[1])
            if not user:
                return httpx.Response(404, json={"error_code": "user_not_found"})
            if method == "GET":
                return httpx.Response(200, json=self._public(user))
            # Supabase 의 비밀번호 정책(유출·흔한 비밀번호 거부)을 흉내 냅니다.
            if len(body["password"]) < 6 or body["password"].lower() in {"password1234", "qwerty123456"}:
                return httpx.Response(422, json={"error_code": "weak_password"})
            user["password"] = body["password"]
            return httpx.Response(200, json={})
        return httpx.Response(404, json={})

    def _rpc(self, name: str, body: dict[str, Any]) -> httpx.Response:
        if name in self.missing_functions:
            return httpx.Response(404, json={"code": "PGRST202"})
        try:
            result = getattr(self, f"_rpc_{name}", lambda _: None)(body)
        except ValueError as error:
            return httpx.Response(400, json={"code": "P0001", "message": str(error)})
        return httpx.Response(200, json=result)

    def _rpc_activity_daily_summary(self, _: dict[str, Any]) -> dict[str, Any]:
        return {}

    def _rpc_activity_log_page(self, _: dict[str, Any]) -> list[Any]:
        return []

    def _rpc_auth_login_blocked(self, body: dict[str, Any]) -> bool:
        return (self.failures.count(body["account_key"]) >= body["account_limit"]
                or self.failures.count(body["ip_key"]) >= body["ip_limit"])

    def _rpc_auth_login_reserve(self, body: dict[str, Any]) -> bool:
        if self._rpc_auth_login_blocked(body):
            return True
        self._rpc_auth_login_record_failure(body)
        return False

    def _rpc_auth_login_release(self, body: dict[str, Any]) -> None:
        for key in (body["account_key"], body["ip_key"]):
            if key in self.failures:
                self.failures.remove(key)
        if body["clear_account"]:
            self._rpc_auth_login_clear(body)

    def _rpc_auth_login_record_failure(self, body: dict[str, Any]) -> None:
        self.failures += [body["account_key"], body["ip_key"]]

    def _rpc_auth_login_clear(self, body: dict[str, Any]) -> None:
        self.failures = [key for key in self.failures if key != body["account_key"]]

    def _target(self, body: dict[str, Any]) -> dict[str, Any]:
        if self.profiles.get(body["actor"], {}).get("role") != "owner":
            raise ValueError("actor_not_owner")
        if body["actor"] == body["target"]:
            raise ValueError("self_change")
        if body["target"] not in self.profiles:
            raise ValueError("not_found")
        row = self.profiles[body["target"]]
        if row["role"] == "owner":
            raise ValueError("target_is_owner")
        return row

    def _rpc_member_register(self, body: dict[str, Any]) -> None:
        if self.profiles.get(body["actor"], {}).get("role") != "owner":
            raise ValueError("actor_not_owner")
        if body["target"] in self.profiles:
            raise ValueError("already_registered")
        self.profiles[body["target"]] = {
            "user_id": body["target"], "role": body["new_role"], "real_name": body["new_real_name"],
            "display_name": body["new_display_name"], "team_name": body["new_team_name"],
            "character_key": body["new_character_key"], "login_allowed": True,
            "must_change_password": body["temporary_password"],
        }
        self.audit.append(("member_create", body["target"]))

    def _rpc_member_update_access(self, body: dict[str, Any]) -> None:
        row = self._target(body)
        if body["new_role"] is not None:
            row["role"] = body["new_role"]
        if body["new_login_allowed"] is not None:
            row["login_allowed"] = body["new_login_allowed"]

    def _rpc_member_check_password_reset(self, body: dict[str, Any]) -> None:
        self._target(body)

    def _rpc_member_record_password_reset(self, body: dict[str, Any]) -> None:
        self._target(body)["must_change_password"] = True

    def _rpc_member_complete_password_change(self, body: dict[str, Any]) -> None:
        self.profiles[body["target"]]["must_change_password"] = False
        self.audit.append(("password_change", body["target"]))

    # ---------- 초대 링크(20261224_member_invitations.sql) ----------

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    def _rpc_member_invitation_issue(self, body: dict[str, Any]) -> dict[str, Any]:
        row = self._target(body)
        if not row["login_allowed"]:
            raise ValueError("login_blocked")
        if not row["must_change_password"]:
            raise ValueError("invitation_not_needed")
        now = self._now()
        if any(
            item["user_id"] == body["target"] and item["delivery_status"] != "failed"
            and datetime.fromisoformat(item["created_at"]) > now - timedelta(seconds=30)
            for item in self.invitations
        ):
            raise ValueError("invitation_too_soon")
        for item in self.invitations:
            if item["user_id"] == body["target"] and item["used_at"] is None and item["revoked_at"] is None:
                item["revoked_at"] = now.isoformat()
        seconds = min(max(body["valid_seconds"], 600), 7 * 24 * 3600)
        created = {
            "id": str(uuid.uuid4()), "user_id": body["target"], "token_hash": body["new_token_hash"],
            "delivery_status": "pending", "resend_email_id": None, "created_by": body["actor"],
            "created_at": now.isoformat(), "expires_at": (now + timedelta(seconds=seconds)).isoformat(),
            "sent_at": None, "used_at": None, "revoked_at": None,
        }
        self.invitations.append(created)
        return {"invitation_id": created["id"], "expires_at": created["expires_at"]}

    def _invitation(self, invitation_id: str) -> dict[str, Any] | None:
        return next((row for row in self.invitations if row["id"] == invitation_id), None)

    def _rpc_member_invitation_mark_delivery(self, body: dict[str, Any]) -> None:
        row = self._invitation(body["invitation"])
        if not row or row["delivery_status"] != "pending":
            return
        row["delivery_status"] = "sent" if body["delivered"] else "failed"
        row["resend_email_id"] = body["email_id"]
        if body["delivered"]:
            row["sent_at"] = self._now().isoformat()
        else:
            row["revoked_at"] = row["revoked_at"] or self._now().isoformat()

    def _rpc_member_invitation_claim(self, body: dict[str, Any]) -> dict[str, Any]:
        now = self._now()
        for row in self.invitations:
            profile = self.profiles.get(row["user_id"], {})
            if (
                row["token_hash"] == body["token"] and row["used_at"] is None and row["revoked_at"] is None
                and datetime.fromisoformat(row["expires_at"]) > now and row["delivery_status"] == "sent"
                and profile.get("role") != "owner" and profile.get("login_allowed") and profile.get("must_change_password")
            ):
                row["used_at"] = now.isoformat()
                return {"invitation_id": row["id"], "user_id": row["user_id"]}
        raise ValueError("invitation_invalid")

    # ---------- OFFICE 접속 상태(20261225_office_presence.sql) ----------

    def _rpc_office_presence_heartbeat(self, body: dict[str, Any]) -> None:
        row = self.profiles.get(body["member"], {})
        if row.get("role") not in ("owner", "admin") or not row.get("login_allowed") or row.get("must_change_password"):
            raise ValueError("not_staff")
        current = self.presence.get(body["connection"])
        if current and current["user_id"] != body["member"]:
            return  # 다른 회원의 연결 ID 는 갱신하지 않습니다(on conflict ... where).
        self.presence[body["connection"]] = {"user_id": body["member"], "last_seen_at": self._now()}

    def _rpc_office_presence_leave(self, body: dict[str, Any]) -> None:
        current = self.presence.get(body["connection"])
        if current and current["user_id"] == body["member"]:
            del self.presence[body["connection"]]

    def _rpc_office_presence_seats(self, body: dict[str, Any]) -> list[dict[str, Any]]:
        since = self._now() - timedelta(seconds=min(max(body["ttl_seconds"], 30), 600))
        return [
            {
                "character_key": row["character_key"],
                "online": row["login_allowed"] and not row["must_change_password"] and any(
                    item["user_id"] == user_id and item["last_seen_at"] > since for item in self.presence.values()
                ),
            }
            for user_id, row in self.profiles.items()
            if row["role"] in ("owner", "admin") and row.get("character_key")
        ]

    def _rpc_member_invitation_unclaim(self, body: dict[str, Any]) -> None:
        row = self._invitation(body["invitation"])
        if row and row["used_at"] and row["revoked_at"] is None and datetime.fromisoformat(row["expires_at"]) > self._now():
            row["used_at"] = None
