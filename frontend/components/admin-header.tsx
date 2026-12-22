"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { api } from "@/lib/api";
import type { AuthUser } from "@/store/auth-store";

type AdminHeaderProps = {
  title: string;
  user: AuthUser;
  /** 다른 관리자 페이지로 이동하는 버튼 */
  children?: ReactNode;
};

export function AdminHeader({ title, user, children }: AdminHeaderProps) {
  const { logoutToHome } = useAuthNavigation();
  const [loggingOut, setLoggingOut] = useState(false);
  const [error, setError] = useState("");

  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    setError("");
    try {
      await api("/logout", {});
      logoutToHome();
    } catch (err) {
      setError(err instanceof Error ? err.message : "로그아웃 오류");
    } finally {
      setLoggingOut(false);
    }
  }

  return (
    <header className="flex flex-wrap items-center justify-between gap-4 border-b border-foreground/70 px-6 py-4">
      <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        {children}
        <Button asChild variant="outline" className="min-w-20 border-foreground/70 shadow-none">
          <Link
            href="/"
            aria-disabled={loggingOut}
            className={loggingOut ? "pointer-events-none opacity-50" : undefined}
          >
            홈
          </Link>
        </Button>
        <span className="text-sm font-medium">{user.display_name}</span>
        <Button
          type="button"
          variant="outline"
          className="min-w-20 border-foreground/70 shadow-none"
          onClick={handleLogout}
          disabled={loggingOut}
        >
          {loggingOut ? "로그아웃 중…" : "로그아웃"}
        </Button>
      </div>
      {error && (
        <p role="alert" className="w-full text-sm text-destructive">
          {error}
        </p>
      )}
    </header>
  );
}
