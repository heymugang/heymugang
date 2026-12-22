"use client";

import { useEffect, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { Navbar } from "@/components/navbar";
import { PasswordChangeForm } from "@/components/password-change-form";
import { api } from "@/lib/api";
import { useAuthStore } from "@/store/auth-store";

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const user = useAuthStore((state) => state.user);
  const loadSession = useAuthStore((state) => state.loadSession);

  useEffect(() => {
    void loadSession();
  }, [loadSession]);

  // 화면 접속 기록: 오늘 방문자 집계(기존) + 접속 및 활동 이력의 화면 조회. 새로고침 중복은 백엔드가 막습니다.
  useEffect(() => {
    api("/visit", { path: pathname }).catch(() => {});
  }, [pathname]);

  const checkingSession = user === undefined && pathname !== "/saju";

  return (
    <div
      className={`flex flex-col bg-background text-foreground ${
        pathname === "/chat" && user ? "h-dvh" : "min-h-svh"
      }`}
    >
      <Navbar />
      <div className="flex min-h-0 flex-1 flex-col">
        {checkingSession ? (
          <div className="flex flex-1 items-center justify-center bg-background p-6">
            <p role="status" className="text-sm text-muted-foreground">
              로그인 상태 확인 중…
            </p>
          </div>
        ) : user?.must_change_password ? (
          <PasswordChangeForm forced />
        ) : (
          children
        )}
      </div>
    </div>
  );
}
