"use client";

import { LoginPanel } from "@/components/login-panel";
import { PasswordChangeForm } from "@/components/password-change-form";
import { useAuthStore } from "@/store/auth-store";

// 계정 설정(OWNER·ADMIN·USER 공통). 게스트는 계정이 없어 로그인 화면을 보여 줍니다.
export default function AccountPage() {
  const user = useAuthStore((state) => state.user);

  if (!user || user.role === "guest") return <LoginPanel />;
  return <PasswordChangeForm />;
}
