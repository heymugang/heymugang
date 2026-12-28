"use client";

import { AccessDenied } from "@/components/access-denied";
import { LoginPanel } from "@/components/login-panel";
import { OwnerTotpSetup } from "@/components/owner-totp-setup";
import { useAuthStore } from "@/store/auth-store";

// 최고관리자(OWNER)의 Google OTP 등록·재설정. 실제 권한 검증은 FastAPI owner_login 과 OwnerTotpService 가 합니다.
export default function OwnerOtpPage() {
  const user = useAuthStore((state) => state.user);

  if (!user) return <LoginPanel />;
  if (user.role !== "owner") {
    return <AccessDenied message="최고관리자 계정으로 로그인해야 이 페이지에 접근할 수 있습니다." />;
  }
  return <OwnerTotpSetup />;
}
