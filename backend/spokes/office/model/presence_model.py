from typing import Literal

from pydantic import BaseModel

# HEYMUGANG OFFICE 접속 상태 API 계약: 필드명이 frontend/lib/office-presence.ts 의 타입과 같아야 합니다.
# 자리 = 캐릭터. DB 컬럼 member_profiles.character_key 의 값과 같아야 합니다.
SeatCharacter = Literal["dog", "penguin", "fennec_fox", "cat"]


class PresenceConnection(BaseModel):
    # 브라우저 탭이 만든 무작위 UUID. 계정과 묶여 저장되며 응답으로 내보내지 않습니다.
    connection_id: str


class PresenceAck(BaseModel):
    ok: Literal[True]
    # 다음 heartbeat 까지 기다릴 시간(초)
    heartbeat_seconds: int


class SeatPresence(BaseModel):
    """자리별 접속 여부만 담습니다. 이름·이메일·IP·토큰·마지막 접속 시각은 넣지 않습니다."""
    character_key: SeatCharacter
    online: bool


class OfficePresence(BaseModel):
    seats: list[SeatPresence]
    # 마지막 heartbeat 후 이 시간이 지나면 공석으로 바뀝니다(초)
    ttl_seconds: int
    # 화면이 다시 확인할 간격(초)
    poll_seconds: int
    # False: 접속 상태 DB 설정(20261225_office_presence.sql) 전이라 확인할 수 없음
    available: bool
