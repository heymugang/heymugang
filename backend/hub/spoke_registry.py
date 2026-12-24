from dataclasses import dataclass, field
from typing import Literal

from fastapi import APIRouter

from contact.controller.contact_controller import router as contact_router
from contact.controller.mailbox_controller import router as mailbox_router
from hub.orchestrator.adapter.inbound.api.v1.router.orchestrator_router import router as orchestrator_router
from spokes.admin.controller.admin_controller import owner_router as activity_log_router
from spokes.admin.controller.admin_controller import router as admin_router
from spokes.chat.controller.chat_controller import router as chat_router
from spokes.guest.persona.adapter.inbound.api.v1.router.persona_router import admin_router as saju_admin_router
from spokes.guest.persona.adapter.inbound.api.v1.router.persona_router import router as saju_router
from spokes.launcher.feature.controller.feature_controller import router as feature_router
from spokes.member.controller.invitation_controller import router as member_invitation_router
from spokes.member.controller.member_controller import router as member_router
from spokes.member.controller.mypage_controller import router as mypage_router
from spokes.messenger.adapter.inbound.api.v1.router.messenger_router import router as messenger_router
from spokes.office.controller.presence_controller import router as office_presence_router
from spokes.seoul.controller.cctv_controller import router as cctv_router
from spokes.titanic.adapter.inbound.api.v1.router.titanic_router import router as titanic_router

# 접근 등급: Facade 가 등급마다 보안 의존성을 정해 Hub 에 넘깁니다(facade/gateway/facade_gateway.py).
# - public: 허용된 프론트엔드 Origin 이면 누구나 / member: 지정 회원(OWNER·ADMIN·USER)
# - member_or_guest: 지정 회원 또는 게스트 / admin: OWNER·ADMIN / owner: 최고관리자(OWNER)만
AccessLevel = Literal["public", "member", "member_or_guest", "admin", "owner"]

# 활동 이력의 '서비스 이용'으로 기록할 서비스 이름. DB 컬럼 activity_logs.service 의 check 제약 값 중 하나여야 합니다.
UsageService = Literal["titanic", "saju", "cctv", "chat", "feature"]


@dataclass(frozen=True)
class SpokeEntry:
    name: str
    router: APIRouter
    access: AccessLevel
    # 성공 응답을 '서비스 이용'으로 기록할 API: (메서드, 경로) → 서비스 이름
    activities: dict[tuple[str, str], UsageService] = field(default_factory=dict)


class SpokeRegistry:
    """Hub 의 기능 목록: 어떤 Spoke 가 있고, 각 Spoke 를 어떤 접근 등급으로 열지 한곳에서 정합니다.

    새 Spoke 는 여기에만 등록합니다(main.py·Facade 수정 불필요). contact·persona 는 현재 위치 그대로 Spoke 로 등록합니다.
    """

    def __init__(self):
        pass

    def entries(self) -> tuple[SpokeEntry, ...]:
        return (
            SpokeEntry("titanic", titanic_router, "public", {("POST", "/titanic/predict"): "titanic"}),
            SpokeEntry("saju", saju_router, "public", {("GET", "/saju/lunar-calendar"): "saju"}),
            SpokeEntry("cctv", cctv_router, "public", {("POST", "/cctv"): "cctv", ("POST", "/cctv/simulation"): "cctv"}),
            # 이메일 문의는 비로그인 방문자도 쓰므로 Origin 검사만 하고, 반복 발송은 Service 에서 막습니다.
            SpokeEntry("contact", contact_router, "public"),
            # 피처작업(파일 업로드)은 로그인한 회원만 사용할 수 있습니다.
            SpokeEntry("feature", feature_router, "member", {("POST", "/feature/upload"): "feature"}),
            SpokeEntry("chat", chat_router, "member_or_guest", {("POST", "/chat"): "chat"}),
            # 관리자 대시보드 통계: 집계 숫자만(OWNER·ADMIN)
            SpokeEntry("admin", admin_router, "admin"),
            # 접속 및 활동 이력(OWNER 전용)
            SpokeEntry("activity_logs", activity_log_router, "owner"),
            # CEO 만수 우편함(외부 방문자 이메일 포함, OWNER 전용)
            SpokeEntry("mailbox", mailbox_router, "owner"),
            # 만수도령 사주 요청 관리(OWNER 전용)
            SpokeEntry("saju_admin", saju_admin_router, "owner"),
            # 회원 관리: 목록·계정 생성·권한 변경·로그인 허용/차단·비밀번호 재설정·초대 메일(OWNER 전용)
            SpokeEntry("member", member_router, "owner"),
            # 초대 메일 링크로 최초 비밀번호 설정: 로그인 전이라 Origin 검사만 하고, 링크 검증은 Service·DB 함수가 합니다.
            SpokeEntry("member_invitation", member_invitation_router, "public"),
            # 마이페이지: 로그인한 회원 본인 정보·이용 내역(OWNER·ADMIN·USER, 게스트 불가)
            SpokeEntry("mypage", mypage_router, "member"),
            # HEYMUGANG OFFICE 실시간 접속 상태: 자리별 접속 여부 조회·heartbeat(OWNER·ADMIN)
            SpokeEntry("office_presence", office_presence_router, "admin"),
            # HEYMUGANG TEAM 메신저: 팀·그룹·1:1 대화(OWNER·ADMIN, 방 참여 여부는 DB 함수가 매번 확인)
            SpokeEntry("messenger", messenger_router, "admin"),
            # Manager 오케스트레이터(hub/orchestrator): 작업 내용으로 라운지 담당 에이전트 선택(OWNER 전용)
            SpokeEntry("orchestrator", orchestrator_router, "owner"),
        )

    def activities(self) -> dict[tuple[str, str], UsageService]:
        merged: dict[tuple[str, str], UsageService] = {}
        for entry in self.entries():
            merged.update(entry.activities)
        return merged
