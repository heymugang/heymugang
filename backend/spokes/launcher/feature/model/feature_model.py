from pydantic import BaseModel, Field

# Vercel 함수 요청 본문 상한(4.5MB) 안에 base64 JSON 이 들어가도록 원본은 3MB 로 제한합니다.
# Supabase 버킷 feature-uploads 의 file_size_limit 도 같은 값입니다.
MAX_UPLOAD_BYTES = 3 * 1024 * 1024
# base64 는 원본 3바이트를 4글자로 늘리므로 원본 상한에 맞춰 길이를 제한합니다.
MAX_BASE64_LENGTH = (MAX_UPLOAD_BYTES + 2) // 3 * 4
# 압축을 풀거나 표로 펼쳤을 때 서버를 오래 붙잡는 파일을 막는 상한
MAX_UNZIPPED_BYTES = 30 * 1024 * 1024
MAX_TABLE_ROWS = 200_000
MAX_TABLE_COLUMNS = 500
# XLSX 는 칸마다 XML 을 풀어 CSV 보다 훨씬 느리므로 전체 칸 수도 제한합니다.
MAX_XLSX_CELLS = 300_000
# 업로드 결과 미리보기로 돌려줄 최대 행 수
PREVIEW_ROW_LIMIT = 20


class FeatureModel:

    def __init__(self):
        pass


# POST /feature/upload 요청·응답 스키마: 필드명이 frontend/components/feature-upload.tsx 의 타입과 같아야 합니다.
class FeatureUploadRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1, max_length=MAX_BASE64_LENGTH)


# 업로드한 표의 미리보기: XLSX 는 첫 번째 시트, 값은 화면 표시용 문자열(빈 칸은 "")입니다.
class FeaturePreview(BaseModel):
    row_count: int  # 머리글을 뺀 전체 데이터 행 수
    column_count: int
    columns: list[str]
    rows: list[list[str]]  # 앞에서부터 최대 PREVIEW_ROW_LIMIT 행


class FeatureUploadResult(BaseModel):
    file_name: str
    size: int
    preview: FeaturePreview
