"use client";

import { LoginPanel } from "@/components/login-panel";
import { MyPage } from "@/components/my-page";
import { useAuthStore } from "@/store/auth-store";

// 마이페이지(OWNER·ADMIN·USER 공통). 게스트·비로그인은 계정이 없어 로그인 화면을 보여 주고, 백엔드도 /mypage 를 거부합니다.
export default function AccountPage() {
  const user = useAuthStore((state) => state.user);

  if (!user || user.role === "guest") return <LoginPanel />;
  return <MyPage />;
}
