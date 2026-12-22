import type { CharacterKey } from "@/store/auth-store";

// 회원 관리 API 계약: backend/spokes/member/model/member_model.py 의 Pydantic 모델과 필드명이 같아야 합니다.
export type MemberRole = "owner" | "admin" | "user";
export type AssignableRole = "admin" | "user";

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

// 화면 표시용 이름(표현 영역)
export const ROLE_LABELS: Record<MemberRole, string> = {
  owner: "OWNER",
  admin: "ADMIN",
  user: "USER",
};
