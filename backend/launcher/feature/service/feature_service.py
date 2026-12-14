import base64
import binascii
import logging
import re
from pathlib import Path

from fastapi import HTTPException

from ..model.feature_model import (
    MAX_UPLOAD_BYTES,
    FeatureUploadRequest,
    FeatureUploadResult,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
# 경로 구분자·제어문자 등을 제거하고 한글·영문·숫자·공백·._- 만 남깁니다.
UNSAFE_CHARS = re.compile(r"[^\w가-힣 .\-]")
logger = logging.getLogger("uvicorn.error")


class FeatureService:

    def __init__(self):
        pass

    def _safe_file_name(self, file_name: str) -> str:
        name = UNSAFE_CHARS.sub("_", Path(file_name.replace("\\", "/")).name).strip(" .")
        if Path(name).suffix.lower() not in ALLOWED_EXTENSIONS or not Path(name).stem:
            raise HTTPException(400, "CSV 또는 XLSX 파일만 업로드할 수 있습니다.")
        return name

    def _unique_path(self, file_name: str) -> Path:
        path = DATA_DIR / file_name
        stem, suffix = path.stem, path.suffix
        index = 1
        while path.exists():
            path = DATA_DIR / f"{stem}_{index}{suffix}"
            index += 1
        return path

    def save_upload(self, data: FeatureUploadRequest) -> FeatureUploadResult:
        file_name = self._safe_file_name(data.file_name)
        try:
            content = base64.b64decode(data.content_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(400, "파일 내용을 읽을 수 없습니다.") from None
        if not content:
            raise HTTPException(400, "빈 파일은 업로드할 수 없습니다.")
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "파일은 10MB 이하만 업로드할 수 있습니다.")

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        path = self._unique_path(file_name)
        path.write_bytes(content)
        logger.info("feature upload saved: %s (%d bytes)", path.name, len(content))
        return FeatureUploadResult(file_name=path.name, size=len(content))
