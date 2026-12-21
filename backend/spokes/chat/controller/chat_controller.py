from fastapi import APIRouter

from ..model.chat_model import ChatAnswer, ChatQuestion
from ..service.chat_service import ChatService

# 채팅 Spoke. 접근 권한(회원 또는 게스트)은 Hub 등록 시 Facade 의존성으로 겁니다.
# Router 는 요청 수신, Pydantic 입력 검증, Service 호출, 응답 반환만 합니다.
router = APIRouter(include_in_schema=False)


@router.post("/chat")
def chat(data: ChatQuestion) -> ChatAnswer:
    return ChatService().answer(data.question)
