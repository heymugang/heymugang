import type { CharacterKey } from "@/store/auth-store";

// 회원 관리 API 계약: backend/spokes/member/model/member_model.py 의 Pydantic 모델과 필드명이 같아야 합니다.
export type MemberRole = "owner" | "admin" | "user";
export type AssignableRole = "admin" | "user";

/** 초대 메일 상태(최근 초대 1건 기준) */
export type InvitationStatus = "not_sent" | "pending" | "sent" | "failed" | "expired" | "used" | "revoked";

export type MemberInvitation = {
  status: InvitationStatus;
  sent_at: string | null;
  expires_at: string | null;
  used_at: string | null;
  /** Resend 의 최근 전달 이벤트(예: delivered, bounced). 상태 확인 API 에서만 채워집니다. */
  delivery_event: string | null;
};

export type MemberItem = {
  user_id: string;
  email: string;
  real_name: string | null;
  display_name: string;
  /** null: 지정 회원으로 등록되지 않은 기존 계정(로그인 불가) */
  role: MemberRole | null;
  team_name: string | null;
  character_key: CharacterKey | null;
  login_allowed: boolean;
  must_change_password: boolean;
  created_at: string | null;
  last_sign_in_at: string | null;
  /** null: 초대 기능 DB 설정 전이라 확인할 수 없음 */
  invitation: MemberInvitation | null;
};

export type MemberList = {
  items: MemberItem[];
  total_count: number;
};

export type MemberRegister = {
  real_name: string;
  role: AssignableRole;
  team_name: string | null;
};

export type MemberCreate = MemberRegister & {
  email: string;
  password: string;
};

export type MemberRoleUpdate = { role: AssignableRole };
export type MemberLoginAccessUpdate = { login_allowed: boolean };
export type MemberPasswordReset = { password: string };
export type MemberActionResult = { user_id: string; ok: true };

// 초대 메일(최고관리자): GET /admin/members/{id}/invitation/preview, GET·POST /admin/members/{id}/invitation
export type InvitationPreview = { role: AssignableRole; subject: string; html: string };
export type InvitationSendResult = { user_id: string; invitation: MemberInvitation };

// 최초 비밀번호 설정(링크를 받은 회원): POST /member-invitations/verify, /member-invitations/complete
export type InvitationTokenRequest = { token: string };
export type InvitationInfo = { email: string; display_name: string; role: AssignableRole; expires_at: string };
export type InvitationComplete = InvitationTokenRequest & { new_password: string; password_confirmation: string };
export type InvitationCompleteResult = { ok: true };

export const INVITATION_STATUS_LABELS: Record<InvitationStatus, string> = {
  not_sent: "미발송",
  pending: "발송 중",
  sent: "발송됨",
  failed: "발송 실패",
  expired: "링크 만료",
  used: "설정 완료",
  revoked: "무효화됨",
};

// 화면 표시용 이름(표현 영역)
export const ROLE_LABELS: Record<MemberRole, string> = {
  owner: "OWNER",
  admin: "ADMIN",
  user: "USER",
};
