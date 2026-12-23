from typing import Literal


# 아래 값 목록은 DB 컬럼 activity_logs 의 check 제약과 같아야 합니다.
ActorType = Literal["visitor", "guest", "member"]
ServiceName = Literal["home", "titanic", "saju", "cctv", "chat", "feature", "auth", "admin", "other"]
ActivityType = Literal["visit", "page_view", "service_use", "login", "signup", "logout", "guest_start"]
ActivitySort = Literal["newest", "oldest"]
