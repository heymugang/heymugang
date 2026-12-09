"use client";

import { useEffect, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { Navbar } from "@/components/navbar";
import { api } from "@/lib/api";
import { useAuthStore } from "@/store/auth-store";

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const user = useAuthStore((state) => state.user);
  const loadSession = useAuthStore((state) => state.loadSession);

  useEffect(() => {
    void loadSession();
    api("/visit", {}).catch(() => {});
  }, [loadSession]);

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
        ) : (
          children
        )}
      </div>
    </div>
  );
}
