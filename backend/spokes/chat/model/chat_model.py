from pydantic import BaseModel


# POST /chat 요청·응답 스키마(backend/main.py 의 Question 과 응답 {"answer": ...} 그대로).
# 필드명이 frontend/components/chat.tsx 의 요청·응답 타입과 같아야 합니다.
class ChatQuestion(BaseModel):
    question: str


class ChatAnswer(BaseModel):
    answer: str
