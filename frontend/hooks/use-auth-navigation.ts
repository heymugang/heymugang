"use client";

import { useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/store/auth-store";

export function useAuthNavigation() {
  const router = useRouter();
  const setUser = useAuthStore((state) => state.setUser);

  const loginSuccess = useCallback(
    (email: string, isAdmin = false) => {
      setUser({ email, isAdmin, role: isAdmin ? "admin" : "member" });
      router.replace(isAdmin ? "/admin" : "/chat");
    },
    [router, setUser]
  );

  const guestStart = useCallback(() => {
    setUser({ email: null, isAdmin: false, role: "guest" });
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
