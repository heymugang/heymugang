from pydantic import BaseModel, Field

# 지나치게 긴 입력으로 서버를 붙잡지 못하게 합니다. frontend/components/chat.tsx 의 입력란 maxLength 와 같아야 합니다.
MAX_QUESTION_LENGTH = 500


# POST /chat 요청·응답 스키마(backend/main.py 의 Question 과 응답 {"answer": ...} 그대로).
# 필드명이 frontend/components/chat.tsx 의 요청·응답 타입과 같아야 합니다.
class ChatQuestion(BaseModel):
    question: str = Field(max_length=MAX_QUESTION_LENGTH)


class ChatAnswer(BaseModel):
    answer: str
