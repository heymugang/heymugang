from datetime import datetime
from typing import Literal

from pydantic import BaseModel

# API 계약: 필드명은 영어 snake_case 이며 frontend/lib/admin-types.ts 의 TypeScript 타입, DB(activity_logs)와 1:1 로 같아야 합니다.
# 아래 값 목록은 DB 컬럼 activity_logs 의 check 제약과 같아야 합니다.
ActorType = Literal["visitor", "guest", "member"]
ServiceName = Literal["home", "titanic", "saju", "cctv", "chat", "feature", "auth", "admin", "other"]
ActivityType = Literal["visit", "page_view", "service_use", "login", "signup", "logout", "guest_start"]
ActivitySort = Literal["newest", "oldest"]


class ServiceUsage(BaseModel):
    service: ServiceName
    today_count: int
    retained_count: int


# GET /admin/stats 응답 스키마. email·today_visitors·total_members 는 기존 필드(그대로 유지)입니다.
class AdminStats(BaseModel):
    email: str
    today_visitors: int
    total_members: int
    today_total_visitors: int
    today_member_visitors: int
    today_guest_visitors: int
    today_anonymous_visitors: int
    service_usage: list[ServiceUsage]


# GET /admin/activity-logs 응답 스키마. 사용자 식별 번호는 가명(actor_key)만 내려줍니다.
class ActivityLogItem(BaseModel):
    id: int
    actor_type: ActorType
    actor_key: str
    service: ServiceName
    activity_type: ActivityType
    first_seen_at: datetime
    occurred_at: datetime


class ActivityLogList(BaseModel):
    items: list[ActivityLogItem]
    total_count: int
    limit: int
    offset: int
