import base64
import binascii
import csv
import io
import json
import logging
import os
import re
import uuid
import zipfile
from collections.abc import Iterable, Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import openpyxl
import pandas as pd
from fastapi import HTTPException

from ..model.feature_model import (
    MAX_TABLE_COLUMNS,
    MAX_TABLE_ROWS,
    MAX_UNZIPPED_BYTES,
    MAX_UPLOAD_BYTES,
    MAX_XLSX_CELLS,
    PREVIEW_ROW_LIMIT,
    FeaturePreview,
    FeatureUploadRequest,
    FeatureUploadResult,
)

# 업로드 파일은 Supabase Storage 비공개 버킷에 보관합니다.
# Vercel 함수의 파일 시스템은 읽기 전용이고 요청이 끝나면 사라지므로 로컬 디스크에 저장하지 않습니다.
STORAGE_BUCKET = "feature-uploads"
CONTENT_TYPES = {
    ".csv": "text/csv",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
ALLOWED_EXTENSIONS = set(CONTENT_TYPES)
# 경로 구분자·제어문자 등을 제거하고 한글·영문·숫자·공백·._- 만 남깁니다.
UNSAFE_CHARS = re.compile(r"[^\w가-힣 .\-]")
KST = timezone(timedelta(hours=9))
# 국내 공공데이터 CSV 는 CP949(EUC-KR)인 경우가 많아 UTF-8 다음으로 시도합니다.
CSV_ENCODINGS = ("utf-8-sig", "cp949")
logger = logging.getLogger("uvicorn.error")


class FeatureService:

    def __init__(self):
        pass

    def _safe_file_name(self, file_name: str) -> str:
        name = UNSAFE_CHARS.sub("_", Path(file_name.replace("\\", "/")).name).strip(" .")
        if Path(name).suffix.lower() not in ALLOWED_EXTENSIONS or not Path(name).stem:
            raise HTTPException(400, "CSV 또는 XLSX 파일만 업로드할 수 있습니다.")
        return name

    @staticmethod
    def _check_table_size(row_widths: Iterable[int], max_cells: int | None = None) -> None:
        """행을 하나씩 세다가 상한을 넘으면 바로 멈춥니다(표 전체를 메모리에 올리기 전에 검사)."""
        widest = 0
        for row_count, width in enumerate(row_widths, start=1):
            widest = max(widest, width)
            if row_count > MAX_TABLE_ROWS or widest > MAX_TABLE_COLUMNS:
                raise HTTPException(
                    413, f"표가 너무 큽니다. {MAX_TABLE_ROWS:,}행, {MAX_TABLE_COLUMNS}열 이하만 업로드할 수 있습니다."
                )
            if max_cells and row_count * widest > max_cells:
                raise HTTPException(413, f"표가 너무 큽니다. {max_cells:,}칸 이하로 줄이거나 CSV 로 업로드해 주세요.")

    @staticmethod
    def _xlsx_row_widths(content: bytes) -> Iterator[int]:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_UNZIPPED_BYTES:
                raise HTTPException(413, "압축을 풀면 너무 큰 파일입니다. 내용을 줄여 다시 업로드해 주세요.")
        workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            sheet = workbook.worksheets[0]
            # 파일이 적어 둔 표 크기는 믿지 않고 실제 칸을 셉니다.
            sheet.reset_dimensions()
            for row in sheet.iter_rows(values_only=True):
                yield len(row)
        finally:
            workbook.close()

    @staticmethod
    def _read_table(file_name: str, content: bytes) -> pd.DataFrame:
        """CSV 는 인코딩을 차례로 시도하고, XLSX 는 첫 번째 시트를 읽습니다. 값은 모두 문자열로 둡니다."""
        try:
            if Path(file_name).suffix.lower() == ".xlsx":
                FeatureService._check_table_size(FeatureService._xlsx_row_widths(content), MAX_XLSX_CELLS)
                table = pd.read_excel(io.BytesIO(content), sheet_name=0, dtype=str, engine="openpyxl")
            else:
                for encoding in CSV_ENCODINGS:
                    try:
                        text = io.StringIO(content.decode(encoding), newline="")
                        FeatureService._check_table_size(len(row) for row in csv.reader(text))
                        table = pd.read_csv(io.BytesIO(content), dtype=str, encoding=encoding)
                        break
                    except UnicodeDecodeError:
                        continue
                else:
                    raise HTTPException(400, "CSV 파일의 글자 인코딩을 읽을 수 없습니다(UTF-8 또는 CP949).")
        except HTTPException:
            raise
        except Exception as error:  # 손상·형식 오류 등 사용자 파일에서 나는 모든 파싱 오류
            logger.info("feature upload parse failed: %s", type(error).__name__)
            raise HTTPException(400, "표 형식으로 읽을 수 없는 파일입니다.") from None
        return table.fillna("")

    @staticmethod
    def _to_preview(table: pd.DataFrame) -> FeaturePreview:
        return FeaturePreview(
            row_count=len(table),
            column_count=len(table.columns),
            columns=[str(column) for column in table.columns],
            rows=[
                [str(value) for value in row]
                for row in table.head(PREVIEW_ROW_LIMIT).itertuples(index=False)
            ],
        )

    @staticmethod
    def _object_key(file_name: str) -> str:
        # Storage 키는 한글을 허용하지 않아 날짜 폴더 + UUID 로 만들고, 원래 이름은 메타데이터에 둡니다.
        suffix = Path(file_name).suffix.lower()
        return f"{datetime.now(KST):%Y%m%d}/{uuid.uuid4().hex}{suffix}"

    def _store(self, file_name: str, content: bytes) -> str:
        url = os.getenv("SUPABASE_URL", "").rstrip("/")
        service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        if not url or not service_key:
            raise HTTPException(503, "백엔드의 파일 저장소 환경 변수를 확인하세요.")

        key = self._object_key(file_name)
        metadata = json.dumps({"original_name": file_name}, ensure_ascii=False)
        headers = {
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": CONTENT_TYPES[Path(file_name).suffix.lower()],
            "x-metadata": base64.b64encode(metadata.encode("utf-8")).decode("ascii"),
        }
        try:
            with httpx.Client(timeout=30) as client:
                result = client.post(
                    f"{url}/storage/v1/object/{STORAGE_BUCKET}/{key}",
                    headers=headers,
                    content=content,
                )
        except httpx.RequestError as error:
            logger.warning("feature upload storage request failed: %s", type(error).__name__)
            raise HTTPException(502, "파일 저장소에 연결할 수 없습니다.") from None

        if not result.is_success:
            # 원시 오류 응답은 프론트로 내려주지 않고 상태 코드만 기록합니다.
            logger.warning("feature upload storage error: status=%s", result.status_code)
            raise HTTPException(502, "파일을 저장하지 못했습니다.")
        return key

    def save_upload(self, data: FeatureUploadRequest) -> FeatureUploadResult:
        file_name = self._safe_file_name(data.file_name)
        try:
            content = base64.b64decode(data.content_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(400, "파일 내용을 읽을 수 없습니다.") from None
        if not content:
            raise HTTPException(400, "빈 파일은 업로드할 수 없습니다.")
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                413, f"파일은 {MAX_UPLOAD_BYTES // (1024 * 1024)}MB 이하만 업로드할 수 있습니다."
            )

        # 표로 읽히는지 먼저 확인한 뒤 저장합니다.
        preview = self._to_preview(self._read_table(file_name, content))
        key = self._store(file_name, content)
        logger.info("feature upload saved: %s/%s (%d bytes)", STORAGE_BUCKET, key, len(content))
        return FeatureUploadResult(file_name=file_name, size=len(content), preview=preview)
