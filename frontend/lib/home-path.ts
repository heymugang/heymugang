import type { UserRole } from "@/store/auth-store";

/** OWNER 전용 관리자 페이지 */
export const OWNER_ADMIN_PATH = "/admin/owner";
/** OWNER 의 Google OTP 등록·재설정 */
export const OWNER_OTP_PATH = "/admin/owner-otp";
/** 팀(ADMIN) 공용 관리자 페이지. OWNER 도 방문할 수 있습니다. */
export const TEAM_ADMIN_PATH = "/admin";

const HOME_PATHS: Record<UserRole, string> = {
  owner: OWNER_ADMIN_PATH,
  admin: TEAM_ADMIN_PATH,
  user: "/chat",
  guest: "/",
};

/** 로그인한 뒤 역할별로 이동할 첫 화면 */
export function homePath(role: UserRole): string {
  return HOME_PATHS[role];
}
