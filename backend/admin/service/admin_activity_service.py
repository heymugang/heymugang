import logging
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from ..model.admin_model import ActivityType, ActorType, ServiceName
from ..repository.admin_repository import AdminRepository

KST = timezone(timedelta(hours=9))
PAGE_VIEW_BUCKET_MINUTES = 30
logger = logging.getLogger("uvicorn.error")

# 실제 기능을 쓰는 API(성공 응답만) → (서비스, 활동 유형). 요청 본문은 읽지 않습니다.
API_ACTIVITIES: dict[tuple[str, str], tuple[ServiceName, ActivityType]] = {
    ("POST", "/titanic/predict"): ("titanic", "service_use"),
    ("GET", "/saju/lunar-calendar"): ("saju", "service_use"),
    ("POST", "/cctv"): ("cctv", "service_use"),
    ("POST", "/cctv/simulation"): ("cctv", "service_use"),
    ("POST", "/chat"): ("chat", "service_use"),
    ("POST", "/feature/upload"): ("feature", "service_use"),
    ("POST", "/login"): ("auth", "login"),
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
    "admin": "admin",
}


class AdminActivityService:
    """Use case: 요청을 활동 유형으로 분류하고, 새로고침 중복을 막는 키를 붙여 활동 로그로 저장합니다."""

    def __init__(self, repository: AdminRepository | None = None):
        self.repository = repository or AdminRepository()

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
        activity = API_ACTIVITIES.get((method, path))
        return [activity] if activity else []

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
