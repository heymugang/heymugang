from uuid import UUID

from fastapi import APIRouter, Request

from ..model.member_model import (
    InvitationPreview,
    InvitationSendResult,
    MemberActionResult,
    MemberCreate,
    MemberList,
    MemberLoginAccessUpdate,
    MemberPasswordReset,
    MemberRegister,
    MemberRoleUpdate,
)
from ..service.invitation_service import InvitationService
from ..service.member_service import MemberService

# 회원 관리(최고관리자 전용). 권한 검증은 Hub 등록 시(backend/hub/spoke_registry.py, 접근 등급 owner) Facade 의 require_owner 의존성으로 겁니다(request.state.member 를 채웁니다).
# Router 는 요청 수신, Pydantic 입력 검증, Service 호출, 응답 반환만 합니다.
router = APIRouter(prefix="/admin/members", tags=["member"], include_in_schema=False)


@router.get("")
async def list_members() -> MemberList:
    return await MemberService().list_members()


@router.post("")
async def create_member(data: MemberCreate, request: Request) -> MemberActionResult:
    return await MemberService().create_member(request.state.member.user_id, data)


@router.post("/{user_id}/register")
async def register_member(user_id: UUID, data: MemberRegister, request: Request) -> MemberActionResult:
    return await MemberService().register_member(request.state.member.user_id, str(user_id), data)


@router.post("/{user_id}/role")
async def update_role(user_id: UUID, data: MemberRoleUpdate, request: Request) -> MemberActionResult:
    return await MemberService().update_role(request.state.member.user_id, str(user_id), data.role)


@router.post("/{user_id}/login-access")
async def update_login_access(
    user_id: UUID, data: MemberLoginAccessUpdate, request: Request
) -> MemberActionResult:
    return await MemberService().update_login_access(request.state.member.user_id, str(user_id), data.login_allowed)


@router.post("/{user_id}/password")
async def reset_password(user_id: UUID, data: MemberPasswordReset, request: Request) -> MemberActionResult:
    return await MemberService().reset_password(request.state.member.user_id, str(user_id), data.password)


# ---------- 초대 메일: 미리보기·발송(재발송)·상태 확인 ----------

@router.get("/{user_id}/invitation")
async def invitation_status(user_id: UUID) -> InvitationSendResult:
    return await InvitationService().status(str(user_id), with_delivery_event=True)


@router.get("/{user_id}/invitation/preview")
async def invitation_preview(user_id: UUID) -> InvitationPreview:
    return await InvitationService().preview(str(user_id))


@router.post("/{user_id}/invitation")
async def send_invitation(user_id: UUID, request: Request) -> InvitationSendResult:
    return await InvitationService().send(request.state.member.user_id, str(user_id))
