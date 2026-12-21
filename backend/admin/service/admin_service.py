import asyncio
from datetime import date, datetime, timedelta, timezone
from typing import Any, get_args

from ..model.admin_model import (
    ActivityLogItem,
    ActivityLogList,
    ActivitySort,
    ActorType,
    AdminStats,
    ServiceName,
    ServiceUsage,
)
from ..repository.admin_repository import AdminRepository

KST = timezone(timedelta(hours=9))
# 대시보드 '서비스별 이용 횟수'에 보여 줄 서비스(실제 기능 API 가 있는 서비스)
USAGE_SERVICES: tuple[ServiceName, ...] = ("titanic", "saju", "cctv", "chat", "feature")


class AdminService:
    """Use case: 관리자 대시보드 통계와 접속·활동 이력 조회. 집계 결과를 응답 모델로 가공합니다."""

    def __init__(self, repository: AdminRepository | None = None):
        self.repository = repository or AdminRepository()

    @staticmethod
    def today_kst() -> str:
        return datetime.now(KST).date().isoformat()

    async def read_stats(self, admin_email: str) -> AdminStats:
        today = self.today_kst()
        today_visitors, total_members, summary = await asyncio.gather(
            self.repository.find_daily_visit_count(today),
            self.repository.count_members(),
            self.repository.find_daily_summary(today),
        )
        usage_today: dict[str, Any] = summary.get("service_usage_today") or {}
        usage_retained: dict[str, Any] = summary.get("service_usage_retained") or {}
        return AdminStats(
            email=admin_email,
            today_visitors=today_visitors,
            total_members=total_members,
            today_total_visitors=int(summary.get("total_visitors") or 0),
            today_member_visitors=int(summary.get("member_visitors") or 0),
            today_guest_visitors=int(summary.get("guest_visitors") or 0),
            today_anonymous_visitors=int(summary.get("anonymous_visitors") or 0),
            service_usage=[
                ServiceUsage(
                    service=service,
                    today_count=int(usage_today.get(service) or 0),
                    retained_count=int(usage_retained.get(service) or 0),
                )
                for service in USAGE_SERVICES
            ],
        )

    async def read_activity_logs(
        self,
        *,
        target_date: date | None,
        actor_type: ActorType | None,
        service: ServiceName | None,
        sort: ActivitySort,
        limit: int,
        offset: int,
    ) -> ActivityLogList:
        rows = await self.repository.find_activity_page(
            {
                "target_date": target_date.isoformat() if target_date else None,
                "filter_actor_type": actor_type,
                "filter_service": service,
                "newest_first": sort == "newest",
                "page_limit": limit,
                "page_offset": offset,
            }
        )
        valid_actor_types = set(get_args(ActorType))
        return ActivityLogList(
            items=[
                ActivityLogItem(
                    id=int(row["id"]),
                    actor_type=row["actor_type"],
                    actor_key=str(row["actor_key"]),
                    service=row["service"],
                    activity_type=row["activity_type"],
                    first_seen_at=row["first_seen_at"],
                    occurred_at=row["occurred_at"],
                )
                for row in rows
                if row.get("actor_type") in valid_actor_types
            ],
            total_count=int(rows[0]["total_count"]) if rows else 0,
            limit=limit,
            offset=offset,
        )
