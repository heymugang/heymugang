"use client";

import Link from "next/link";
import { AdminDashboard } from "@/components/admin-dashboard";
import { LoginPanel } from "@/components/login-panel";
import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/store/auth-store";

export default function AdminPage() {
  const user = useAuthStore((state) => state.user);

  if (!user) return <LoginPanel />;

  if (!user.isAdmin) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center bg-background p-6 text-center">
        <h1 className="text-xl font-semibold">접근 권한이 없습니다</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          관리자 계정으로 로그인해야 관리자 페이지에 접근할 수 있습니다.
        </p>
        <div className="mt-5 flex gap-3">
          <Button asChild variant="outline">
            <Link href="/">홈으로 이동</Link>
          </Button>
          <Button asChild>
            <Link href="/chat">채팅으로 이동</Link>
          </Button>
        </div>
      </div>
    );
  }

  return <AdminDashboard email={user.email ?? ""} />;
}
