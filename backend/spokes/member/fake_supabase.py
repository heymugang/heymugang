import json
import uuid
from typing import Any

import httpx


class FakeSupabase:
    """테스트 전용: Supabase Auth·REST 를 메모리로 흉내 냅니다(운영 코드에서 import 하지 않음, 실제 서버에 접속하지 않음).

    DB 함수의 규칙은 backend/migrations/20261222_member_rbac.sql·20261223_login_attempt_limit.sql 과 같게 유지합니다.
    """

    def __init__(self):
        self.users: dict[str, dict[str, Any]] = {}
        self.profiles: dict[str, dict[str, Any]] = {}
        self.sessions: dict[str, str] = {}
        self.failures: list[str] = []
        self.audit: list[tuple[str, str]] = []
        # 아직 적용하지 않은 마이그레이션의 DB 함수 이름(호출하면 PostgREST 처럼 404)
        self.missing_functions: set[str] = set()

    def add_user(self, email: str, password: str) -> str:
        user_id = str(uuid.uuid4())
        self.users[user_id] = {"id": user_id, "email": email, "password": password}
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
        if path == "token":
            for user in self.users.values():
                if user["email"] == body["email"] and user["password"] == body["password"]:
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
            self.users[path.rsplit("/", 1)[1]]["password"] = body["password"]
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
