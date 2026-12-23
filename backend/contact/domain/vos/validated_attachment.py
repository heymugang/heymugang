from dataclasses import dataclass


@dataclass
class ValidatedAttachment:
    file_name: str
    content: bytes
    content_base64: str
    content_type: str
