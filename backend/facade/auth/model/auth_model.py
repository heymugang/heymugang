from typing import Literal

from pydantic import BaseModel

# 접속자 신분: 비로그인 방문자 / 게스트 / 회원. DB 컬럼 activity_logs.actor_type 의 check 제약과 같아야 합니다.
ActorType = Literal["visitor", "guest", "member"]


# POST /login, /signup 요청 스키마(backend/main.py 에서 이동)
class Credentials(BaseModel):
    email: str
    password: str


# POST /auth/guest 응답 스키마: 필드명이 frontend/store/auth-store.ts 의 타입과 같아야 합니다.
class GuestSessionResult(BaseModel):
    role: Literal["guest"]


# 활동 기록용 가명 신분(내부 전달용, API 응답으로 내보내지 않습니다).
# 원래 값(사용자 ID, 쿠키 값)은 담지 않고 HMAC 가명만 담습니다.
class ActorIdentity(BaseModel):
    actor_type: ActorType
    actor_key: str
    visitor_key: str
