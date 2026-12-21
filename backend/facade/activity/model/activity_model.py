from typing import Literal

from pydantic import BaseModel, Field

# 활동 기록 값 목록: DB 컬럼 activity_logs 의 check 제약과 같아야 합니다(backend/migrations/20261221_activity_logs.sql).
ServiceName = Literal["home", "titanic", "saju", "cctv", "chat", "feature", "auth", "admin", "other"]
ActivityType = Literal["visit", "page_view", "service_use", "login", "signup", "logout", "guest_start"]
ActorType = Literal["visitor", "guest", "member"]


# POST /visit 요청 스키마(선택): 지금 보고 있는 화면 경로. 경로는 서비스 이름으로만 바꿔 기록하고 저장하지 않습니다.
class VisitRequest(BaseModel):
    path: str | None = Field(default=None, max_length=200)


# POST /visit 응답 스키마(기존 {"ok": true, "counted": bool} 그대로)
class VisitResult(BaseModel):
    ok: bool
    counted: bool
