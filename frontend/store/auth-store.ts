import { create } from "zustand";
import { api } from "@/lib/api";

export type AuthUser = {
  email: string;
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
      const me = await api<{ email: string; is_admin?: boolean }>("/me");
      set({ user: { email: me.email, isAdmin: Boolean(me.is_admin) } });
    } catch {
      set({ user: null });
    }
  },
}));
