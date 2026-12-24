import re
import unicodedata
from dataclasses import dataclass
from pathlib import PurePosixPath

from ..constants.messenger_constants import MAX_ATTACHMENT_BYTES, MAX_FILE_NAME_LENGTH, AttachmentKind

# 첨부파일 형식 판별 규칙: 프론트엔드가 보낸 형식(MIME)을 믿지 않고, 파일 내용의 시작 바이트(매직 바이트)로 정합니다.
# 실행 파일·HTML·SVG(스크립트를 담을 수 있음) 등 목록에 없는 형식은 받지 않습니다.
# 허용 형식은 DB 의 messenger_attachments.content_type 검사 값과 같게 유지합니다.
IMAGE_SIGNATURES: tuple[tuple[bytes, str, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
    (b"GIF87a", "image/gif", ".gif"),
    (b"GIF89a", "image/gif", ".gif"),
)
ZIP_TYPES = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".zip": "application/zip",
}
TEXT_TYPES = {".txt": "text/plain", ".md": "text/plain", ".log": "text/plain", ".csv": "text/csv"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f\"\\/:*?<>|]")


@dataclass(frozen=True)
class AttachmentType:
    content_type: str
    kind: AttachmentKind
    extension: str


class AttachmentRejected(ValueError):
    """받을 수 없는 첨부파일(화면에 보여 줄 이유 문구를 담습니다)."""


class AttachmentStrategy:

    def __init__(self):
        pass

    @staticmethod
    def safe_name(file_name: str) -> str:
        """경로·제어 문자를 지운 표시용 파일 이름(최대 120자, 확장자 유지)."""
        name = unicodedata.normalize("NFC", file_name or "").replace("\\", "/").rsplit("/", 1)[-1]
        name = CONTROL_CHARS.sub("_", name).strip(" .")
        if not name:
            name = "file"
        if len(name) > MAX_FILE_NAME_LENGTH:
            suffix = PurePosixPath(name).suffix[:16]
            name = name[: MAX_FILE_NAME_LENGTH - len(suffix)] + suffix
        return name

    def inspect(self, file_name: str, content: bytes) -> AttachmentType:
        if not content:
            raise AttachmentRejected("빈 파일은 보낼 수 없습니다.")
        if len(content) > MAX_ATTACHMENT_BYTES:
            raise AttachmentRejected("첨부파일은 3MB 이하만 보낼 수 있습니다.")
        extension = PurePosixPath(file_name.lower()).suffix
        for signature, content_type, image_extension in IMAGE_SIGNATURES:
            if content.startswith(signature):
                return self._image(extension, content_type, image_extension)
        if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
            return self._image(extension, "image/webp", ".webp")
        if extension in IMAGE_EXTENSIONS:
            raise AttachmentRejected("이미지 파일의 내용이 올바르지 않습니다.")
        if content.startswith(b"%PDF-"):
            if extension != ".pdf":
                raise AttachmentRejected("파일 이름과 내용의 형식이 다릅니다.")
            return AttachmentType("application/pdf", "file", ".pdf")
        if content.startswith(b"PK\x03\x04"):
            if extension not in ZIP_TYPES:
                raise AttachmentRejected("파일 이름과 내용의 형식이 다릅니다.")
            return AttachmentType(ZIP_TYPES[extension], "file", extension)
        if extension in TEXT_TYPES and self._is_text(content):
            return AttachmentType(TEXT_TYPES[extension], "file", extension)
        raise AttachmentRejected("보낼 수 없는 파일 형식입니다. 이미지, PDF, 문서(docx·xlsx·pptx), zip, txt·csv 만 보낼 수 있습니다.")

    @staticmethod
    def _image(extension: str, content_type: str, image_extension: str) -> AttachmentType:
        # 확장자가 없거나 이미지 확장자면 내용 기준 형식으로, 다른 형식의 확장자(.pdf 등)면 거부합니다.
        if extension and extension not in IMAGE_EXTENSIONS:
            raise AttachmentRejected("파일 이름과 내용의 형식이 다릅니다.")
        return AttachmentType(content_type, "image", image_extension)

    @staticmethod
    def _is_text(content: bytes) -> bool:
        if b"\x00" in content:
            return False
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError:
            return False
        return True
