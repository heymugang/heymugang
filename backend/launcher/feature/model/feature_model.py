from pydantic import BaseModel, Field

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
# base64 는 원본 3바이트를 4글자로 늘리므로 원본 상한에 맞춰 길이를 제한합니다.
MAX_BASE64_LENGTH = (MAX_UPLOAD_BYTES + 2) // 3 * 4


class FeatureModel:

    def __init__(self):
        pass


# POST /feature/upload 요청·응답 스키마: 필드명이 frontend/components/feature-upload.tsx 의 타입과 같아야 합니다.
class FeatureUploadRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1, max_length=MAX_BASE64_LENGTH)


class FeatureUploadResult(BaseModel):
    file_name: str
    size: int
