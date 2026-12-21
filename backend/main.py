"""헤이무강 백엔드 진입점(Main).

Main → Facade → Hub → Spoke
- Main: 앱 생성과 CORS 설정 후 Facade 에 연결을 맡깁니다. API·인증·업무 로직을 직접 두지 않습니다.
- Facade(backend/facade): 모든 요청의 입구. Origin·로그인·관리자·게스트 검사, 인증 API, 접속·활동 기록
- Hub(backend/hub): Spoke 목록과 접근 등급, Spoke 라우터 묶음
- Spoke(backend/spokes, contact, persona): 기능별 Controller → Service → Repository
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from facade.config.facade_config import FRONTEND_ORIGINS
from facade.gateway.facade_gateway import FacadeGateway

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

FacadeGateway().mount(app)
