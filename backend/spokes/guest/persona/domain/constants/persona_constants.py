from typing import Literal

# 사주 요청 처리 상태: DB 컬럼 saju_requests.status 의 check 제약과 같아야 합니다.
SajuRequestStatus = Literal["processing", "completed", "failed"]

# 관리자 사주 요청 목록에서 한 번에 보여 줄 최대 개수
DEFAULT_LIST_LIMIT = 100
