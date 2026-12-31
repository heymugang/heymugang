"use client";

import { useEffect, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { MessengerRoot } from "@/components/messenger/messenger-root";
import { Navbar } from "@/components/navbar";
import { PasswordChangeForm } from "@/components/password-change-form";
import { useOfficeHeartbeat } from "@/hooks/use-office-heartbeat";
import { api } from "@/lib/api";
import { OWNER_OTP_PATH } from "@/lib/home-path";
import { useAuthStore } from "@/store/auth-store";

// 홈 개편 화면. 상단 메뉴까지 보라색 테마(globals.css 의 .theme-mugang)를 적용하고, 나머지 화면은 기존 색을 유지합니다.
const MUGANG_THEME_PATHS = ["/", "/self-discovery", "/data"];

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const user = useAuthStore((state) => state.user);
  const loadSession = useAuthStore((state) => state.loadSession);

  useEffect(() => {
    void loadSession();
  }, [loadSession]);

  // OWNER·ADMIN 접속 상태(HEYMUGANG OFFICE 자리). 임시 비밀번호 상태에서는 보내지 않습니다.
  const isStaff = Boolean(user?.is_admin && !user.must_change_password);
  useOfficeHeartbeat(isStaff);

  // 화면 접속 기록: 오늘 방문자 집계(기존) + 접속 및 활동 이력의 화면 조회. 새로고침 중복은 백엔드가 막습니다.
  useEffect(() => {
    api("/visit", { path: pathname }).catch(() => {});
  }, [pathname]);

  // 초대 메일의 비밀번호 설정 화면은 로그인 상태와 관계없이 열립니다(로그인 전 회원이 쓰는 화면).
  const isSetPassword = pathname === "/set-password";
  // 임시 비밀번호 상태의 OWNER 도 추가 인증을 마쳐야 비밀번호를 바꿀 수 있어, OTP를 등록하는 화면은 가리지 않습니다.
  const isOwnerOtp = pathname === OWNER_OTP_PATH;
  const checkingSession = user === undefined && pathname !== "/saju" && !isSetPassword;

  return (
    <div
      className={`flex flex-col bg-background text-foreground ${
        pathname === "/chat" && user ? "h-dvh" : "min-h-svh"
      } ${MUGANG_THEME_PATHS.includes(pathname) ? "theme-mugang" : ""}`}
    >
      <Navbar />
      <div className="flex min-h-0 flex-1 flex-col">
        {checkingSession ? (
          <div className="flex flex-1 items-center justify-center bg-background p-6">
            <p role="status" className="text-sm text-muted-foreground">
              로그인 상태 확인 중…
            </p>
          </div>
        ) : user?.must_change_password && !isSetPassword && !isOwnerOtp ? (
          <PasswordChangeForm forced />
        ) : (
          children
        )}
      </div>
      {/* HEYMUGANG TEAM 메신저: OWNER·ADMIN 에게만 보이며, 권한은 백엔드가 요청마다 다시 확인합니다. */}
      {isStaff && <MessengerRoot />}
    </div>
  );
}
