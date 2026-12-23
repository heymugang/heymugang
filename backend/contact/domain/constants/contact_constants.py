from typing import Literal


# 첨부파일 원본 총용량 상한. base64 로 늘어나도(약 4MB) Vercel 함수 요청 본문 상한(4.5MB) 안에 들어갑니다.
MAX_TOTAL_ATTACHMENT_BYTES = 3 * 1024 * 1024
MAX_ATTACHMENT_COUNT = 3
# base64 는 원본 3바이트를 4글자로 늘리므로 원본 상한에 맞춰 길이를 제한합니다.
MAX_BASE64_LENGTH = (MAX_TOTAL_ATTACHMENT_BYTES + 2) // 3 * 4
MAX_MESSAGE_LENGTH = 5000
MIN_MESSAGE_LENGTH = 5
MAX_SEARCH_LENGTH = 100

DeliveryStatus = Literal["pending", "sent", "failed"]

# 첨부파일 테이블 이름. 저장소가 돌려주는 문의 행에 같은 키로 첨부 목록(또는 개수)이 함께 담깁니다.
ATTACHMENTS_TABLE = "contact_attachments"
