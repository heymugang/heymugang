from fastapi import APIRouter, Cookie, Depends, Request, Response

from ...config.facade_config import VISIT_COOKIE
from ...security.security_guard import require_frontend
from ..model.activity_model import VisitRequest, VisitResult
from ..service.activity_service import ActivityService

# Facade 접속 기록 API. 경로·의존성·응답은 backend/main.py 의 /visit 과 같습니다.
# Router 는 요청 수신, Pydantic 입력 검증, Service 호출, 응답(쿠키 포함) 반환만 합니다.
router = APIRouter(include_in_schema=False)


@router.post("/visit", dependencies=[Depends(require_frontend)])
async def record_visit(
    request: Request,
    response: Response,
    data: VisitRequest | None = None,
    naebiseo_visited: str | None = Cookie(default=None),
) -> VisitResult:
    # 활동 기록 미들웨어가 접속·화면 조회를 기록할 수 있게 화면 경로를 넘깁니다(daily_visits 집계와 별개).
    request.state.activity_page_path = data.path if data else None
    counted, today = await ActivityService().count_daily_visit(naebiseo_visited)
    if counted:
        response.set_cookie(VISIT_COOKIE, today, httponly=True, samesite="lax", max_age=86400)
    return VisitResult(ok=True, counted=counted)
