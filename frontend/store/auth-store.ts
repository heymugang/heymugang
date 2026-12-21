import { create } from "zustand";
import { api } from "@/lib/api";

// GET /me 응답 계약: backend/facade/auth/service/auth_service.py 의 read_me 응답과 키가 같아야 합니다.
export type UserRole = "admin" | "member" | "guest";

export type MeResponse = {
  email: string | null;
  is_admin: boolean;
  role: UserRole;
};

export type AuthUser = {
  /** 게스트는 이메일이 없습니다(null). */
  email: string | null;
  role: UserRole;
  isAdmin: boolean;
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
      const me = await api<MeResponse>("/me");
      set({ user: { email: me.email, role: me.role, isAdmin: Boolean(me.is_admin) } });
    } catch {
      set({ user: null });
    }
  },
}));
