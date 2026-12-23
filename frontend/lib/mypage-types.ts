import type { MemberRole } from "@/lib/member-types";
import type { CharacterKey } from "@/store/auth-store";

// GET /mypage 응답 계약: backend/spokes/member/model/member_model.py 의 MyPage 와 필드명이 같아야 합니다.
export type ActivityServiceName = "home" | "titanic" | "saju" | "cctv" | "chat" | "feature" | "auth" | "admin" | "other";
export type ActivityKind = "service_use" | "page_view" | "login";

export type MyServiceUsage = {
  service: ActivityServiceName;
  use_count: number;
  view_count: number;
  last_used_at: string | null;
};

export type MyActivity = {
  service: ActivityServiceName;
  activity_type: ActivityKind;
  occurred_at: string;
};

export type MyPage = {
  email: string;
  display_name: string;
  role: MemberRole;
  character_key: CharacterKey | null;
  created_at: string | null;
  last_sign_in_at: string | null;
  usage_available: boolean;
  services: MyServiceUsage[];
  recent_activities: MyActivity[];
};

// 화면 표시용 이름(표현 영역)
export const SERVICE_LABELS: Record<ActivityServiceName, string> = {
  home: "홈",
  titanic: "타이타닉",
  saju: "만수도령의 사주방",
  cctv: "CCTV",
  chat: "채팅",
  feature: "피처작업",
  auth: "로그인",
  admin: "관리자",
  other: "기타",
};

export const ACTIVITY_LABELS: Record<ActivityKind, string> = {
  service_use: "기능 사용",
  page_view: "화면 방문",
  login: "로그인",
};
