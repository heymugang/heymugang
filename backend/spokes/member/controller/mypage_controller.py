from fastapi import APIRouter, Request, Response

from ..model.member_model import MyPage
from ..service.mypage_service import MypageService

# 마이페이지(로그인한 회원 본인). Hub 에 접근 등급 member 로 등록합니다(게스트·비로그인 401, 임시 비밀번호 상태 403).
# 경로에 회원 ID 를 받지 않습니다: 항상 Facade 가 확인한 요청자(request.state.member) 본인만 조회합니다.
router = APIRouter(prefix="/mypage", tags=["member"], include_in_schema=False)


@router.get("")
async def read_mypage(request: Request, response: Response) -> MyPage:
    response.headers["Cache-Control"] = "no-store"
    return await MypageService().read(request.state.member)
