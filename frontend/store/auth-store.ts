import { create } from "zustand";
import { api } from "@/lib/api";

export type UserRole = "owner" | "admin" | "user" | "guest";
export type CharacterKey = "dog" | "penguin" | "fennec_fox" | "cat";

// POST /login, POST /auth/password, GET /me 응답 계약: backend/facade/auth/model/auth_model.py 의 SessionResult 와 필드명이 같아야 합니다.
// 화면 표시용 값이며, 실제 권한은 백엔드가 요청마다 다시 확인합니다.
export type AuthUser = {
  /** 게스트는 이메일이 없습니다(null). */
  email: string | null;
  /** 이메일 도메인 이름(확장자 제외). 본명은 내려오지 않습니다. */
  display_name: string;
  role: UserRole;
  /** OWNER·ADMIN: 관리자 대시보드 접근 가능 */
  is_admin: boolean;
  character_key: CharacterKey | null;
  /** true: 임시 비밀번호 상태. 새 비밀번호로 바꾸기 전에는 회원 기능을 쓸 수 없습니다. */
  must_change_password: boolean;
};

type AuthState = {
  /** undefined: session check pending, null: logged out */
  user: AuthUser | null | undefined;
  setUser: (user: AuthUser | null) => void;
  loadSession: () => Promise<void>;
};

export const useAuthStore = create<AuthState>()((set) => ({
  user: undefined,
  setUser: (user) => set({ user }),
  loadSession: async () => {
    try {
      set({ user: await api<AuthUser>("/me") });
    } catch {
      set({ user: null });
    }
  },
}));
