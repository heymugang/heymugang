from abc import ABC, abstractmethod
from typing import Any


# 메신저 저장소 계약: DB 함수(backend/migrations/20261226_team_messenger.sql)를 하나씩 대응합니다.
# 구현은 adapter/outbound/orm/messenger_orm.py. 모든 함수의 member 는 Facade 가 인증한 요청자 UUID 이며,
# DB 함수가 매번 '현재 OWNER·ADMIN 인지'와 '방에 참여 중인지'를 다시 확인합니다.
# 규칙 위반은 HTTP 오류로 바꿔 던집니다: not_staff·forbidden → 403, not_member·not_found → 404, invalid → 422.
class MessengerRepositoryPort(ABC):

    def __init__(self):
        pass

    @abstractmethod
    async def staff(self, member: str) -> list[dict[str, Any]]:
        """현재 OWNER·ADMIN 목록: user_id, display_name, character_key, role"""

    @abstractmethod
    async def profiles(self, member: str, ids: list[str]) -> list[dict[str, Any]]:
        """보낸 사람 표시용 이름·캐릭터(권한이 해제된 회원 포함): user_id, display_name, character_key"""

    @abstractmethod
    async def rooms(self, member: str) -> list[dict[str, Any]]:
        """내가 참여 중인 방 목록(기존 팀원은 서비스 시작 시점부터 전체 팀 방 구성원)"""

    @abstractmethod
    async def room_members(self, member: str, room_id: str) -> list[dict[str, Any]]:
        """방 참여자와 읽음 위치: user_id, joined_at, last_read_message_id"""

    @abstractmethod
    async def create_group(self, member: str, name: str, member_ids: list[str]) -> str:
        """그룹 방 만들기 → 방 ID"""

    @abstractmethod
    async def open_direct(self, member: str, other_id: str) -> str:
        """1:1 방 열기(이미 있으면 그 방) → 방 ID"""

    @abstractmethod
    async def rename_room(self, member: str, room_id: str, name: str) -> None:
        """그룹 방 이름 변경"""

    @abstractmethod
    async def add_members(self, member: str, room_id: str, member_ids: list[str]) -> None:
        """그룹 방에 팀원 초대"""

    @abstractmethod
    async def leave_room(self, member: str, room_id: str) -> None:
        """그룹 방 나가기"""

    @abstractmethod
    async def set_setting(self, member: str, room_id: str, pinned: bool | None, muted: bool | None) -> None:
        """개인 설정(상단 고정·알림 끄기). None 은 기존 값 유지"""

    @abstractmethod
    async def get_messages(self, member: str, message_ids: list[int]) -> list[dict[str, Any]]:
        """볼 수 있는 메시지만 돌려줍니다(참여 중인 방, 참여 시각 이후)."""

    @abstractmethod
    async def list_messages(self, member: str, room_id: str, before: int | None, page_size: int) -> list[int]:
        """before 보다 오래된 메시지 ID(최신순)"""

    @abstractmethod
    async def send_message(
        self,
        member: str,
        room_id: str,
        client_message_id: str,
        body: str,
        reply_to_id: int | None,
        mention_ids: list[str],
        attachment: dict[str, Any] | None,
    ) -> tuple[int, bool]:
        """메시지 저장(같은 client_message_id 는 한 번만) → (메시지 ID, 새로 저장했는지)"""

    @abstractmethod
    async def edit_message(self, member: str, message_id: int, body: str, mention_ids: list[str]) -> None:
        """본인 메시지 수정(멘션도 다시 저장)"""

    @abstractmethod
    async def delete_message(self, member: str, message_id: int) -> list[str]:
        """본인 메시지 삭제 → 지운 첨부파일의 저장 경로"""

    @abstractmethod
    async def set_pin(self, member: str, message_id: int, pinned: bool) -> None:
        """공지 고정/해제(방 참여자 누구나)"""

    @abstractmethod
    async def search(self, member: str, text: str, room_id: str | None, limit: int) -> list[int]:
        """볼 수 있는 메시지 중 본문·첨부파일 이름이 맞는 메시지 ID(최신순)"""

    @abstractmethod
    async def attachment(self, member: str, attachment_id: str) -> dict[str, Any] | None:
        """볼 수 있는 메시지의 첨부 정보: storage_path, file_name, content_type, size_bytes"""

    @abstractmethod
    async def upload_object(self, path: str, content: bytes, content_type: str) -> None:
        """비공개 버킷에 파일 저장(같은 경로 덮어쓰기 금지)"""

    @abstractmethod
    async def download_object(self, path: str) -> bytes:
        """비공개 버킷에서 파일 읽기"""

    @abstractmethod
    async def remove_objects(self, paths: list[str]) -> None:
        """비공개 버킷에서 파일 지우기(실패해도 메신저 동작은 계속)"""

    @abstractmethod
    async def toggle_reaction(self, member: str, message_id: int, reaction: str) -> bool:
        """감정 반응 추가/취소 → 반응이 남아 있으면 True"""

    @abstractmethod
    async def mark_read(self, member: str, room_id: str, message_id: int) -> None:
        """읽음 위치를 앞으로만 옮깁니다."""

    @abstractmethod
    async def set_typing(self, member: str, room_id: str) -> None:
        """입력 중 표시(잠시 뒤 만료)"""

    @abstractmethod
    async def sync(self, member: str, after: int, limit: int) -> dict[str, Any]:
        """cursor 이후 이벤트: cursor, reset, has_more, events, typing"""

    @abstractmethod
    async def presence_seats(self) -> list[dict[str, Any]] | None:
        """OFFICE 자리별 접속 여부(character_key, online). 기능이 준비되지 않았으면 None"""
