import logging
import os
from typing import Any
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from ....domain.constants.messenger_constants import PRESENCE_TTL_SECONDS, STORAGE_BUCKET
from ....use_cases.ports.messenger_repository_port import MessengerRepositoryPort

# 메신저 저장소: Supabase DB 함수만 호출합니다(테이블은 service_role 도 직접 읽고 쓰지 못함).
# 첨부파일은 비공개 버킷(messenger-attachments)에 백엔드만 올리고 읽습니다.
# 마이그레이션: backend/migrations/20261226_team_messenger.sql
TIMEOUT_SECONDS = 8
STORAGE_TIMEOUT_SECONDS = 20
MISSING_OBJECT_CODES = {"PGRST202", "PGRST205", "42P01", "42883"}
# DB 함수가 던지는 규칙 오류 → HTTP 상태와 화면 문구(원시 오류 응답은 내보내지 않음)
RULE_ERRORS: dict[str, tuple[int, str]] = {
    "not_staff": (403, "메신저는 OWNER·ADMIN 만 사용할 수 있습니다."),
    "forbidden": (403, "본인이 보낸 메시지만 바꿀 수 있습니다."),
    "not_member": (404, "참여 중인 대화방이 아닙니다."),
    "not_found": (404, "메시지를 찾을 수 없습니다."),
    "invalid": (422, "요청 내용을 확인해 주세요."),
}

logger = logging.getLogger("uvicorn.error")


class MessengerOrm(MessengerRepositoryPort):

    def __init__(self):
        pass

    @staticmethod
    def _server() -> tuple[str, dict[str, str]]:
        url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        if not url or not key:
            raise HTTPException(503, "메신저 서버 설정을 확인해 주세요.")
        headers = {"apikey": key}
        if not key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {key}"
        return url, headers

    async def _storage(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        url, headers = self._server()
        headers.update(kwargs.pop("headers", {}))
        try:
            async with httpx.AsyncClient(timeout=STORAGE_TIMEOUT_SECONDS) as client:
                return await client.request(method, f"{url}/storage/v1/{path}", headers=headers, **kwargs)
        except httpx.RequestError as error:
            logger.warning("messenger storage request failed: %s", type(error).__name__)
            raise HTTPException(503, "첨부파일 저장소에 연결할 수 없습니다.") from None

    async def _call(self, function_name: str, params: dict[str, Any], optional: bool = False) -> Any:
        url, headers = self._server()
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                result = await client.post(f"{url}/rest/v1/rpc/{function_name}", headers=headers, json=params)
        except httpx.RequestError as error:
            logger.warning("messenger request failed: %s", type(error).__name__)
            raise HTTPException(503, "메신저 서버에 연결할 수 없습니다.") from None
        if result.is_success:
            return result.json() if result.content else None
        code, message = self._error(result)
        if code == "P0001" and message in RULE_ERRORS:
            status, detail = RULE_ERRORS[message]
            raise HTTPException(status, detail)
        if code in MISSING_OBJECT_CODES:
            if optional:
                return None
            raise HTTPException(503, "메신저 DB 설정이 아직 적용되지 않았습니다.")
        logger.warning("messenger %s error: status=%s code=%s", function_name, result.status_code, code)
        raise HTTPException(503, "메신저 요청을 처리하지 못했습니다.")

    @staticmethod
    def _error(result: httpx.Response) -> tuple[str, str]:
        try:
            payload = result.json()
        except ValueError:
            return "", ""
        if not isinstance(payload, dict):
            return "", ""
        return str(payload.get("code") or ""), str(payload.get("message") or "")

    @staticmethod
    def _rows(value: Any) -> list[dict[str, Any]]:
        return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []

    async def staff(self, member: str) -> list[dict[str, Any]]:
        return self._rows(await self._call("messenger_staff", {"member": member}))

    async def profiles(self, member: str, ids: list[str]) -> list[dict[str, Any]]:
        if not ids:
            return []
        return self._rows(await self._call("messenger_profiles", {"member": member, "ids": ids}))

    async def rooms(self, member: str) -> list[dict[str, Any]]:
        return self._rows(await self._call("messenger_rooms_for", {"member": member}))

    async def room_members(self, member: str, room_id: str) -> list[dict[str, Any]]:
        return self._rows(await self._call("messenger_room_members", {"member": member, "room": room_id}))

    async def create_group(self, member: str, name: str, member_ids: list[str]) -> str:
        params = {"member": member, "room_name": name, "members": member_ids}
        return str(await self._call("messenger_create_group", params))

    async def open_direct(self, member: str, other_id: str) -> str:
        return str(await self._call("messenger_open_direct", {"member": member, "other": other_id}))

    async def rename_room(self, member: str, room_id: str, name: str) -> None:
        await self._call("messenger_rename_room", {"member": member, "room": room_id, "room_name": name})

    async def add_members(self, member: str, room_id: str, member_ids: list[str]) -> None:
        await self._call("messenger_add_members", {"member": member, "room": room_id, "members": member_ids})

    async def leave_room(self, member: str, room_id: str) -> None:
        await self._call("messenger_leave_room", {"member": member, "room": room_id})

    async def set_setting(self, member: str, room_id: str, pinned: bool | None, muted: bool | None) -> None:
        params = {"member": member, "room": room_id, "pin": pinned, "mute": muted}
        await self._call("messenger_set_setting", params)

    async def get_messages(self, member: str, message_ids: list[int]) -> list[dict[str, Any]]:
        if not message_ids:
            return []
        return self._rows(await self._call("messenger_get_messages", {"member": member, "ids": message_ids}))

    async def list_messages(self, member: str, room_id: str, before: int | None, page_size: int) -> list[int]:
        params = {"member": member, "room": room_id, "before": before, "page_size": page_size}
        return self._ids(await self._call("messenger_list_messages", params))

    @staticmethod
    def _ids(value: Any) -> list[int]:
        ids: list[int] = []
        # setof bigint: PostgREST 버전에 따라 [3, 2] 또는 [{"messenger_list_messages": 3}, ...] 로 옵니다.
        for item in value if isinstance(value, list) else []:
            if isinstance(item, dict) and len(item) == 1:
                item = next(iter(item.values()))
            if isinstance(item, int) and not isinstance(item, bool):
                ids.append(item)
        return ids

    async def send_message(
        self,
        member: str,
        room_id: str,
        client_message_id: str,
        body: str,
        reply_to_id: int | None,
        mention_ids: list[str],
        attachment: dict[str, Any] | None,
    ) -> tuple[int, bool]:
        params = {
            "member": member, "room": room_id, "client_id": client_message_id,
            "message_body": body, "reply_to": reply_to_id, "mentions": mention_ids, "attachment": attachment,
        }
        value = await self._call("messenger_send_message", params)
        if not isinstance(value, dict) or not isinstance(value.get("message_id"), int):
            raise HTTPException(503, "메신저 요청을 처리하지 못했습니다.")
        return int(value["message_id"]), value.get("created") is True

    async def edit_message(self, member: str, message_id: int, body: str, mention_ids: list[str]) -> None:
        params = {"member": member, "message": message_id, "message_body": body, "mentions": mention_ids}
        await self._call("messenger_edit_message", params)

    async def delete_message(self, member: str, message_id: int) -> list[str]:
        value = await self._call("messenger_delete_message", {"member": member, "message": message_id})
        return [path for path in value if isinstance(path, str)] if isinstance(value, list) else []

    async def set_pin(self, member: str, message_id: int, pinned: bool) -> None:
        await self._call("messenger_set_pin", {"member": member, "message": message_id, "pin": pinned})

    async def search(self, member: str, text: str, room_id: str | None, limit: int) -> list[int]:
        params = {"member": member, "search_text": text, "room": room_id, "max_rows": limit}
        return self._ids(await self._call("messenger_search", params))

    async def attachment(self, member: str, attachment_id: str) -> dict[str, Any] | None:
        rows = self._rows(await self._call("messenger_attachment", {"member": member, "attachment": attachment_id}))
        return rows[0] if rows else None

    async def upload_object(self, path: str, content: bytes, content_type: str) -> None:
        result = await self._storage(
            "POST", f"object/{STORAGE_BUCKET}/{quote(path)}",
            content=content, headers={"Content-Type": content_type, "x-upsert": "false"},
        )
        if not result.is_success:
            logger.warning("messenger upload failed: status=%s", result.status_code)
            raise HTTPException(503, "첨부파일을 저장하지 못했습니다.")

    async def download_object(self, path: str) -> bytes:
        result = await self._storage("GET", f"object/{STORAGE_BUCKET}/{quote(path)}")
        if result.status_code in (400, 404):
            raise HTTPException(404, "첨부파일을 찾을 수 없습니다.")
        if not result.is_success:
            logger.warning("messenger download failed: status=%s", result.status_code)
            raise HTTPException(503, "첨부파일을 불러오지 못했습니다.")
        return result.content

    async def remove_objects(self, paths: list[str]) -> None:
        if not paths:
            return
        try:
            result = await self._storage("DELETE", f"object/{STORAGE_BUCKET}", json={"prefixes": paths})
        except HTTPException:
            return
        if not result.is_success:
            logger.warning("messenger remove failed: status=%s", result.status_code)

    async def toggle_reaction(self, member: str, message_id: int, reaction: str) -> bool:
        params = {"member": member, "message": message_id, "reaction_key": reaction}
        return (await self._call("messenger_toggle_reaction", params)) is True

    async def mark_read(self, member: str, room_id: str, message_id: int) -> None:
        await self._call("messenger_mark_read", {"member": member, "room": room_id, "message": message_id})

    async def set_typing(self, member: str, room_id: str) -> None:
        await self._call("messenger_set_typing", {"member": member, "room": room_id})

    async def sync(self, member: str, after: int, limit: int) -> dict[str, Any]:
        value = await self._call("messenger_sync", {"member": member, "after": after, "max_rows": limit})
        return value if isinstance(value, dict) else {}

    async def presence_seats(self) -> list[dict[str, Any]] | None:
        try:
            value = await self._call("office_presence_seats", {"ttl_seconds": PRESENCE_TTL_SECONDS}, optional=True)
        except HTTPException:
            # 접속 상태를 못 받아도 메신저는 계속 씁니다(모두 오프라인으로 표시).
            return None
        return None if value is None else self._rows(value)
