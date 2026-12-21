from fastapi import FastAPI, Request

from ...auth.service.auth_service import GUEST_COOKIE, VISITOR_COOKIE, VISITOR_COOKIE_SECONDS, AuthService
from ...config.facade_config import ACCESS_COOKIE, FRONTEND_ORIGINS
from ..model.activity_model import ServiceName
from ..service.activity_service import ActivityService


def install_activity_middleware(app: FastAPI, spoke_activities: dict[tuple[str, str], ServiceName]) -> None:
    """접속 및 활동 이력 기록 미들웨어를 앱에 설치합니다(backend/main.py 의 record_activity 를 그대로 옮김).

    - 허용된 프론트엔드 Origin 요청만 다룹니다.
    - 익명 방문자 식별자 쿠키(naebiseo_vid)가 없으면 발급합니다. 회원·게스트로 바뀌어도 같은 값이라 방문자 수가 한 번만 집계됩니다.
    - 경로·응답 코드만 보고 요청 본문(채팅 내용, 사주 입력, 비밀번호)은 읽지 않으며, IP·User-Agent 도 기록하지 않습니다.
    - spoke_activities: Hub 가 등록한 Spoke 기능 API → 서비스 이름
    """

    @app.middleware("http")
    async def record_activity(request: Request, call_next):
        if request.method == "OPTIONS" or request.headers.get("origin") not in FRONTEND_ORIGINS:
            return await call_next(request)

        auth_service = AuthService()
        visitor_id = request.cookies.get(VISITOR_COOKIE)
        issue_visitor_cookie = not auth_service.is_valid_visitor_id(visitor_id)
        if issue_visitor_cookie:
            visitor_id = auth_service.new_visitor_id()

        response = await call_next(request)

        try:
            activity_service = ActivityService(spoke_activities)
            events = activity_service.events_for(
                request.method,
                request.url.path,
                response.status_code,
                getattr(request.state, "activity_page_path", None),
            )
            if events:
                identity = await auth_service.resolve_actor(
                    visitor_id=visitor_id,
                    access_token=request.cookies.get(ACCESS_COOKIE),
                    guest_cookie=request.cookies.get(GUEST_COOKIE),
                    member_user_id=getattr(request.state, "activity_member_id", None),
                    guest_token=getattr(request.state, "activity_guest_token", None),
                )
                if identity:
                    await activity_service.record(
                        visitor_key=identity.visitor_key,
                        actor_type=identity.actor_type,
                        actor_key=identity.actor_key,
                        events=events,
                    )
        except Exception as error:  # 활동 기록 실패가 원래 응답을 막지 않게 합니다.
            print(f"[activity] record skipped: {type(error).__name__}", flush=True)

        if issue_visitor_cookie:
            response.set_cookie(
                VISITOR_COOKIE, visitor_id, httponly=True, samesite="lax", max_age=VISITOR_COOKIE_SECONDS
            )
        return response
