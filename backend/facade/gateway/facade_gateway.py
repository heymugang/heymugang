from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from hub.hub_router import HubRouter

from ..activity.controller.activity_controller import router as activity_router
from ..activity.middleware.activity_middleware import install_activity_middleware
from ..auth.controller.auth_controller import router as guest_router
from ..auth.controller.auth_controller import session_router
from ..security.security_guard import (
    current_member_or_guest,
    current_user,
    require_admin,
    require_frontend,
    require_owner,
)

# 접근 등급 → 보안 의존성. Hub 는 이 표를 받아 Spoke 라우터에 붙입니다.
# 표에 없는 등급으로 등록된 Spoke 는 앱 시작 시 오류가 나서 열리지 않습니다(기본 거부).
ACCESS_DEPENDENCIES = {
    "public": [Depends(require_frontend)],
    "member": [Depends(require_frontend), Depends(current_user)],
    "member_or_guest": [Depends(require_frontend), Depends(current_member_or_guest)],
    "admin": [Depends(require_frontend), Depends(require_admin)],
    "owner": [Depends(require_frontend), Depends(require_owner)],
}


async def validation_error_response(request: Request, error: RequestValidationError) -> JSONResponse:
    """입력 오류 응답(422)에서 사용자가 보낸 값(비밀번호 등)을 빼고 위치·종류·안내만 돌려줍니다."""
    detail = [{"type": item["type"], "loc": item["loc"], "msg": item["msg"]} for item in error.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})


class FacadeGateway:
    """Facade: 모든 요청의 단일 입구.

    Main 은 이 클래스만 호출하고, Facade 가 자체 API(인증·접속 기록)와 활동 기록 미들웨어를 설치한 뒤
    Hub 에 보안 의존성을 넘겨 Spoke 라우터 묶음을 연결합니다. (Main → Facade → Hub → Spoke)
    """

    def __init__(self, hub: HubRouter | None = None):
        self.hub = hub or HubRouter(ACCESS_DEPENDENCIES)

    def mount(self, app: FastAPI) -> None:
        app.add_exception_handler(RequestValidationError, validation_error_response)
        # 1) 활동 기록 미들웨어: Hub 가 알려 준 Spoke 기능 API 를 '서비스 이용'으로 기록
        install_activity_middleware(app, spoke_activities=self.hub.activities())
        # 2) Facade 자체 API: 로그인·회원가입·로그아웃·현재 사용자, 게스트 시작, 접속 기록
        app.include_router(session_router)
        app.include_router(guest_router, dependencies=[Depends(require_frontend)])
        app.include_router(activity_router)
        # 3) Hub → Spoke
        app.include_router(self.hub.build())
