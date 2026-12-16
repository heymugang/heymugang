import logging

from fastapi import HTTPException

from ..model.cctv_model import CctvRequest, CctvResult, CctvSummary

logger = logging.getLogger("uvicorn.error")
NOT_IMPLEMENTED_DETAIL = "아직 구현되지 않은 기능입니다."


class CctvService:
    """Use case: 데이터 소스 접근, 검증, 필드 매핑과 가공을 맡고 Router 에는 응답 모델만 돌려줍니다."""

    def read_summary(self) -> CctvSummary:
        raw = self._load()
        # 원본 키 → 응답 키(snake_case) 매핑은 Service 에서만 합니다.
        return CctvSummary(item_count=len(raw))

    def create(self, data: CctvRequest) -> CctvResult:
        # 저장·외부 호출 등 실제 처리를 구현한 뒤 프론트엔드에 필요한 최소 필드만 돌려줍니다.
        raise HTTPException(501, NOT_IMPLEMENTED_DETAIL)

    def _load(self) -> list[dict[str, str]]:
        """실제 데이터 소스(파일, 외부 API, Supabase 등)에서 원본 행을 읽습니다.

        구현 전에는 가짜 데이터를 돌려주지 않고 501 로 실패합니다.
        외부 오류 원문(키, 토큰이 섞인 URL 등)은 응답·로그에 남기지 않습니다.
        """
        raise HTTPException(501, NOT_IMPLEMENTED_DETAIL)
