import uuid
from typing import get_args

from fastapi import HTTPException

from ..model.presence_model import OfficePresence, PresenceAck, SeatCharacter, SeatPresence
from ..repository.presence_repository import PresenceNotReadyError, PresenceRepository, PresenceRuleError

# heartbeat 30초마다, 마지막 heartbeat 후 120초가 지나면 공석.
# 브라우저는 숨겨진 탭의 타이머를 최대 1분 간격으로 늦추므로, 만료 시간은 그보다 넉넉하게 둡니다.
HEARTBEAT_SECONDS = 30
TTL_SECONDS = 120
POLL_SECONDS = 15
SEAT_ORDER: tuple[SeatCharacter, ...] = ("dog", "penguin", "fennec_fox", "cat")


class PresenceService:
    """Use case: OFFICE 자리별 실시간 접속 상태.

    - heartbeat·나가기는 Facade 가 인증한 요청자(OWNER·ADMIN) 본인의 연결만 기록·삭제합니다.
    - 접속 여부는 DB 에 저장된 heartbeat 와 만료 시간으로만 정합니다(임의·가짜 값 없음).
    - 응답에는 자리(캐릭터)별 접속 여부만 담고 개인정보·IP·토큰·연결 ID 는 담지 않습니다.
    """

    def __init__(self, repository: PresenceRepository | None = None):
        self.repository = repository or PresenceRepository()

    @staticmethod
    def _connection(value: str) -> str:
        try:
            return str(uuid.UUID(value))
        except ValueError:
            raise HTTPException(422, "연결 정보가 올바르지 않습니다.") from None

    async def heartbeat(self, user_id: str, connection_id: str) -> PresenceAck:
        params = {"member": user_id, "connection": self._connection(connection_id)}
        try:
            await self.repository.call("office_presence_heartbeat", params)
        except PresenceNotReadyError:
            raise HTTPException(503, "접속 상태 기능의 DB 설정이 아직 적용되지 않았습니다.") from None
        except PresenceRuleError:
            raise HTTPException(403, "관리자 권한이 필요합니다.") from None
        return PresenceAck(ok=True, heartbeat_seconds=HEARTBEAT_SECONDS)

    async def leave(self, user_id: str, connection_id: str) -> PresenceAck:
        params = {"member": user_id, "connection": self._connection(connection_id)}
        try:
            await self.repository.call("office_presence_leave", params)
        except PresenceNotReadyError:
            pass
        return PresenceAck(ok=True, heartbeat_seconds=HEARTBEAT_SECONDS)

    async def seats(self) -> OfficePresence:
        try:
            rows = await self.repository.call("office_presence_seats", {"ttl_seconds": TTL_SECONDS})
        except PresenceNotReadyError:
            rows = None
        online = {
            str(row.get("character_key")): row.get("online") is True
            for row in rows or [] if isinstance(row, dict) and row.get("character_key") in get_args(SeatCharacter)
        }
        # 캐릭터가 지정된 OWNER·ADMIN 이 없거나 차단·강등된 자리는 공석입니다.
        return OfficePresence(
            seats=[SeatPresence(character_key=key, online=online.get(key, False)) for key in SEAT_ORDER],
            ttl_seconds=TTL_SECONDS,
            poll_seconds=POLL_SECONDS,
            available=rows is not None,
        )
