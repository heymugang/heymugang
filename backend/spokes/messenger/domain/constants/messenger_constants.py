from typing import Literal

# HEYMUGANG TEAM 메신저 규칙 값. DB 함수(backend/migrations/20261226_team_messenger.sql)의 검사 값과 같게 유지합니다.
RoomKind = Literal["team", "group", "direct"]
Reaction = Literal["heart", "thumbs_up", "thumbs_down", "laugh", "exclamation", "question"]
REACTION_ORDER: tuple[Reaction, ...] = ("heart", "thumbs_up", "thumbs_down", "laugh", "exclamation", "question")

MAX_BODY_LENGTH = 4000
MAX_ROOM_NAME_LENGTH = 40
MAX_GROUP_INVITES = 50
PREVIEW_LENGTH = 120
PAGE_SIZE = 40
MAX_PAGE_SIZE = 100
SYNC_EVENT_LIMIT = 200

# 화면 폴링 간격(초): 창이 열려 있으면 3초, 닫혀 있으면 15초, 탭이 숨겨지면 멈춤(프론트엔드가 이 값을 씁니다).
POLL_OPEN_SECONDS = 3
POLL_IDLE_SECONDS = 15
# 팀원 목록·접속 상태를 다시 받는 간격(초)
MEMBERS_REFRESH_SECONDS = 60
# OFFICE 접속 상태(office_presence_seats)의 만료 시간과 같게 둡니다.
PRESENCE_TTL_SECONDS = 120

# 2차: 첨부·고정·멘션·검색
AttachmentKind = Literal["image", "file"]
MAX_ATTACHMENT_BYTES = 3 * 1024 * 1024
# base64 로 보낸 3MB 파일의 최대 글자 수(4/3 배)
MAX_ATTACHMENT_BASE64 = (MAX_ATTACHMENT_BYTES + 2) // 3 * 4
MAX_FILE_NAME_LENGTH = 120
STORAGE_BUCKET = "messenger-attachments"
MAX_MENTIONS = 50
MAX_PINS_PER_ROOM = 20
MAX_SEARCH_LENGTH = 100
SEARCH_LIMIT = 50

# 화면에 보일 이름이 없을 때
UNKNOWN_MEMBER_NAME = "알 수 없는 팀원"
EMPTY_DIRECT_NAME = "대화 상대 없음"
