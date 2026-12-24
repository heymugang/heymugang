from abc import ABC, abstractmethod

from ..dtos.messenger_dto import (
    CreateGroupRequest,
    InviteMembersRequest,
    MessengerAck,
    MessengerBootstrap,
    MessengerMessage,
    MessengerMessagePage,
    MessengerReadState,
    MessengerRoom,
    MessengerSync,
    RoomSettingsRequest,
    SendMessageRequest,
)


# 메신저 유스케이스 입력 포트: router(adapter)가 호출하는 계약입니다. member 는 Facade 가 인증한 요청자 UUID 입니다.
class MessengerInputPort(ABC):

    def __init__(self):
        pass

    @abstractmethod
    async def bootstrap(self, member: str) -> MessengerBootstrap:
        """처음 열 때: 내 키, 팀원, 방 목록, 읽지 않은 수, 동기화 시작 위치"""

    @abstractmethod
    async def sync(self, member: str, cursor: int, presence: bool) -> MessengerSync:
        """cursor 이후 바뀐 메시지·읽음·방·입력 중 상태"""

    @abstractmethod
    async def list_messages(self, member: str, room_id: str, before: int | None, limit: int) -> MessengerMessagePage:
        """이전 기록(무한 스크롤)"""

    @abstractmethod
    async def send_message(self, member: str, room_id: str, data: SendMessageRequest) -> MessengerMessage:
        """메시지 보내기"""

    @abstractmethod
    async def edit_message(self, member: str, message_id: int, body: str) -> MessengerMessage:
        """본인 메시지 수정"""

    @abstractmethod
    async def delete_message(self, member: str, message_id: int) -> MessengerMessage:
        """본인 메시지 삭제"""

    @abstractmethod
    async def toggle_reaction(self, member: str, message_id: int, reaction: str) -> MessengerMessage:
        """감정 반응 추가/취소"""

    @abstractmethod
    async def mark_read(self, member: str, room_id: str, message_id: int) -> MessengerAck:
        """읽음 처리"""

    @abstractmethod
    async def set_typing(self, member: str, room_id: str) -> MessengerAck:
        """입력 중 표시"""

    @abstractmethod
    async def read_states(self, member: str, room_id: str) -> list[MessengerReadState]:
        """방 참여자별 읽음 위치"""

    @abstractmethod
    async def create_group(self, member: str, data: CreateGroupRequest) -> MessengerRoom:
        """그룹 방 만들기"""

    @abstractmethod
    async def open_direct(self, member: str, member_key: str) -> MessengerRoom:
        """1:1 방 열기"""

    @abstractmethod
    async def rename_room(self, member: str, room_id: str, name: str) -> MessengerRoom:
        """그룹 방 이름 변경"""

    @abstractmethod
    async def invite_members(self, member: str, room_id: str, data: InviteMembersRequest) -> MessengerRoom:
        """그룹 방 초대"""

    @abstractmethod
    async def leave_room(self, member: str, room_id: str) -> MessengerAck:
        """그룹 방 나가기"""

    @abstractmethod
    async def update_settings(self, member: str, room_id: str, data: RoomSettingsRequest) -> MessengerRoom:
        """상단 고정·알림 끄기"""
