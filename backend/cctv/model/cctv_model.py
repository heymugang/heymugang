from pydantic import BaseModel, Field


# API 계약: 필드명은 영어 snake_case 이며 frontend/components/cctv-content.tsx 의 TypeScript 타입과 1:1 로 같아야 합니다.
# 아래 필드는 자리표시자입니다. 실제 데이터에 맞게 바꾸고, 바꿀 때는 Service 매핑과 TS 타입을 함께 고칩니다.


# GET /cctv 응답 스키마
class CctvSummary(BaseModel):
    item_count: int


# POST /cctv 요청 스키마: 입력 검증은 Field 제약으로 합니다.
class CctvRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)


# POST /cctv 응답 스키마: 프론트엔드에 필요한 최소 필드만 둡니다.
class CctvResult(BaseModel):
    name: str
