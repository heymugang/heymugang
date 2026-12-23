import re
from typing import Any, Protocol, get_args

from fastapi import HTTPException

from ..model.member_model import (
    ActivityKind,
    ActivityServiceName,
    MyActivity,
    MyPage,
    MyServiceUsage,
)
from ..repository.member_repository import MemberRepository

# 마이페이지에 늘 보여 줄 서비스(기능 사용이 기록되는 서비스). 순서대로 표시합니다.
USAGE_SERVICES: tuple[ActivityServiceName, ...] = ("chat", "titanic", "saju", "cctv", "feature")
ACTIVITY_KINDS: tuple[ActivityKind, ...] = ("service_use", "page_view", "login")
ACTIVITY_LIMIT = 2000
RECENT_LIMIT = 20
# Facade 가 만든 회원 가명 형식(m_ + 16자리 16진수). 형식이 다르면 조회하지 않습니다.
ACTIVITY_KEY_PATTERN = re.compile(r"^m_[0-9a-f]{16}$")


class RequestMember(Protocol):
    """Facade 가 확인해 request.state.member 로 넘긴 회원(Spoke 는 Facade 를 import 하지 않으므로 필요한 속성만 적습니다)."""
    user_id: str
    email: str
    role: str
    display_name: str
    character_key: str | None
    activity_key: str | None


class MypageService:
    """Use case: 로그인한 회원 '본인'의 계정 정보와 서비스 이용 내역.

    - 조회 대상은 Facade 가 확인한 요청자(request.state.member)뿐입니다. 다른 회원을 지정하는 입력을 받지 않습니다.
    - 이용 내역은 Facade 가 계산해 넘긴 본인 가명(activity_key)으로만 찾습니다(비밀키·원래 ID 는 다루지 않음).
    - 본명·팀은 최고관리자 회원 관리 화면 전용이라 넣지 않습니다.
    """

    def __init__(self, repository: MemberRepository | None = None):
        self.repository = repository or MemberRepository()

    async def read(self, member: RequestMember) -> MyPage:
        user = await self.repository.find_user(member.user_id)
        if not user:
            raise HTTPException(404, "계정을 찾을 수 없습니다.")
        rows = await self._activities(member.activity_key)
        services, recent = self._summarize(rows or [])
        return MyPage(
            email=member.email,
            display_name=member.display_name,
            role=member.role,
            character_key=member.character_key,
            created_at=user.get("created_at"),
            last_sign_in_at=user.get("last_sign_in_at"),
            usage_available=rows is not None,
            services=services,
            recent_activities=recent,
        )

    async def _activities(self, activity_key: str | None) -> list[dict[str, Any]] | None:
        if not activity_key or not ACTIVITY_KEY_PATTERN.fullmatch(activity_key):
            return None
        return await self.repository.find_activities(activity_key, ACTIVITY_KINDS, ACTIVITY_LIMIT)

    @staticmethod
    def _summarize(rows: list[dict[str, Any]]) -> tuple[list[MyServiceUsage], list[MyActivity]]:
        """활동 행(최근 순) → 서비스별 사용·방문 횟수와 최근 활동. 알 수 없는 값은 건너뜁니다."""
        known_services = set(get_args(ActivityServiceName))
        counts: dict[str, dict[str, Any]] = {
            service: {"use_count": 0, "view_count": 0, "last_used_at": None} for service in USAGE_SERVICES
        }
        recent: list[MyActivity] = []
        for row in rows:
            service, kind, occurred_at = row.get("service"), row.get("activity_type"), row.get("occurred_at")
            if service not in known_services or kind not in ACTIVITY_KINDS or not occurred_at:
                continue
            if service in counts and kind != "login":
                entry = counts[service]
                entry["use_count" if kind == "service_use" else "view_count"] += 1
                entry["last_used_at"] = entry["last_used_at"] or str(occurred_at)
            if kind != "page_view" and len(recent) < RECENT_LIMIT:
                recent.append(MyActivity(service=service, activity_type=kind, occurred_at=str(occurred_at)))
        services = [MyServiceUsage(service=service, **counts[service]) for service in USAGE_SERVICES]
        return services, recent
