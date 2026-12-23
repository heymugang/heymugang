from fastapi import APIRouter, Request, Response

from ..model.presence_model import OfficePresence, PresenceAck, PresenceConnection
from ..service.presence_service import PresenceService

# HEYMUGANG OFFICE 실시간 접속 상태. Hub 에 접근 등급 admin(OWNER·ADMIN)으로 등록합니다.
# 요청자는 Facade 가 인증해 request.state.member 로 넘긴 회원이며, 프론트엔드가 보낸 사용자 값은 받지 않습니다.
router = APIRouter(prefix="/office/presence", tags=["office"], include_in_schema=False)


@router.get("")
async def read_presence(response: Response) -> OfficePresence:
    response.headers["Cache-Control"] = "no-store"
    return await PresenceService().seats()


@router.post("/heartbeat")
async def heartbeat(data: PresenceConnection, request: Request) -> PresenceAck:
    return await PresenceService().heartbeat(request.state.member.user_id, data.connection_id)


@router.post("/leave")
async def leave(data: PresenceConnection, request: Request) -> PresenceAck:
    return await PresenceService().leave(request.state.member.user_id, data.connection_id)
