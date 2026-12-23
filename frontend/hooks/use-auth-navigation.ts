"use client";

import { useCallback } from "react";
import { useRouter } from "next/navigation";
import { homePath } from "@/lib/home-path";
import { useAuthStore, type AuthUser } from "@/store/auth-store";

export function useAuthNavigation() {
  const router = useRouter();
  const setUser = useAuthStore((state) => state.setUser);

  const loginSuccess = useCallback(
    (user: AuthUser) => {
      setUser(user);
      router.replace(homePath(user.role));
    },
    [router, setUser]
  );

  const guestStart = useCallback(() => {
    setUser({
      email: null,
      display_name: "게스트",
      role: "guest",
      is_admin: false,
      character_key: null,
      must_change_password: false,
    });
    router.replace("/");
  }, [router, setUser]);

  const unauthorized = useCallback(() => {
    setUser(null);
    router.replace("/login");
  }, [router, setUser]);

  const logoutToHome = useCallback(() => {
    setUser(null);
    router.replace("/");
  }, [router, setUser]);

  return { loginSuccess, guestStart, unauthorized, logoutToHome };
}
