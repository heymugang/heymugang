import logging
from datetime import datetime

from fastapi import HTTPException

from ...config.facade_config import KST, today_kst
from ..model.activity_model import ActivityType, ActorType, ServiceName
from ..repository.activity_repository import ActivityRepository

PAGE_VIEW_BUCKET_MINUTES = 30
logger = logging.getLogger("uvicorn.error")

# Facade 자체 API → (서비스, 활동 유형). Spoke 기능 API 는 Hub 가 알려 줍니다(spoke_activities).
FACADE_ACTIVITIES: dict[tuple[str, str], tuple[ServiceName, ActivityType]] = {
    ("POST", "/login"): ("auth", "login"),
    ("POST", "/auth/google/callback"): ("auth", "login"),
    ("POST", "/signup"): ("auth", "signup"),
    ("POST", "/logout"): ("auth", "logout"),
    ("POST", "/auth/guest"): ("auth", "guest_start"),
}

# 화면 경로의 첫 마디 → 서비스. 경로 자체는 저장하지 않고 서비스 이름만 저장합니다.
PAGE_SERVICES: dict[str, ServiceName] = {
    "": "home",
    "titanic": "titanic",
    "saju": "saju",
    "cctv": "cctv",
    "chat": "chat",
    "feature": "feature",
    "login": "auth",
    "auth": "auth",
    "admin": "admin",
}


class ActivityService:
    """Use case: 접속 집계(daily_visits)와 활동 분류·중복 방지 키 계산·활동 로그 저장."""

    def __init__(
        self,
        spoke_activities: dict[tuple[str, str], ServiceName] | None = None,
        repository: ActivityRepository | None = None,
    ):
        # Hub 가 등록한 Spoke 기능 API(성공 응답만 '서비스 이용'으로 기록)
        self.spoke_activities = spoke_activities or {}
        self.repository = repository or ActivityRepository()

    # ---------- 오늘 방문자 수(기존 /visit 집계 그대로) ----------

    async def count_daily_visit(self, visited_cookie: str | None) -> tuple[bool, str]:
        """(집계했는지, 오늘 날짜)를 돌려줍니다. 같은 브라우저는 쿠키로 하루 한 번만 셉니다."""
        today = today_kst()
        if visited_cookie == today:
            return False, today
        return await self.repository.increment_daily_visit(today), today

    # ---------- 활동 분류 ----------

    @staticmethod
    def classify_page(path: str | None) -> ServiceName:
        first = (path or "/").split("?", 1)[0].strip("/").split("/", 1)[0].lower()
        return PAGE_SERVICES.get(first, "other")

    def events_for(
        self, method: str, path: str, status_code: int, page_path: str | None
    ) -> list[tuple[ServiceName, ActivityType]]:
        if not 200 <= status_code < 300:
            return []
        if method == "POST" and path == "/visit":
            # 화면 접속: 그날 첫 접속(visit) + 서비스 화면 조회(page_view)
            return [("home", "visit"), (self.classify_page(page_path), "page_view")]
        facade_activity = FACADE_ACTIVITIES.get((method, path))
        if facade_activity:
            return [facade_activity]
        spoke_service = self.spoke_activities.get((method, path))
        return [(spoke_service, "service_use")] if spoke_service else []

    @staticmethod
    def _dedupe_key(actor_key: str, service: ServiceName, activity_type: ActivityType, now: datetime) -> str | None:
        day = now.date().isoformat()
        if activity_type == "visit":
            return f"visit:{actor_key}:{day}"
        if activity_type == "page_view":
            bucket = now.minute // PAGE_VIEW_BUCKET_MINUTES
            return f"page:{actor_key}:{service}:{day}T{now.hour:02d}:{bucket}"
        return None

    async def record(
        self,
        *,
        visitor_key: str,
        actor_type: ActorType,
        actor_key: str,
        events: list[tuple[ServiceName, ActivityType]],
    ) -> None:
        """활동 기록은 부가 기능이므로 실패해도 원래 요청에는 영향을 주지 않습니다."""
        if not events:
            return
        now = datetime.now(KST)
        rows = [
            {
                "visitor_key": visitor_key,
                "actor_type": actor_type,
                "actor_key": actor_key,
                "service": service,
                "activity_type": activity_type,
                "dedupe_key": self._dedupe_key(actor_key, service, activity_type, now),
            }
            for service, activity_type in events
        ]
        try:
            await self.repository.insert_activity_rows(rows)
        except HTTPException as error:
            logger.warning("activity record skipped: %s", error.detail)
