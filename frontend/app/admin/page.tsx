"use client";

import Link from "next/link";
import { AccessDenied } from "@/components/access-denied";
import { AdminDashboard } from "@/components/admin-dashboard";
import { LoginPanel } from "@/components/login-panel";
import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/store/auth-store";

// 팀(ADMIN) 공용 관리자 페이지. OWNER 도 방문할 수 있으며, 실제 권한 검증은 FastAPI require_admin 이 합니다.
export default function AdminPage() {
  const user = useAuthStore((state) => state.user);

  if (!user) return <LoginPanel />;

  if (!user.is_admin) {
    return (
      <AccessDenied message="관리자 계정으로 로그인해야 관리자 페이지에 접근할 수 있습니다.">
        <Button asChild>
          <Link href="/chat">채팅으로 이동</Link>
        </Button>
      </AccessDenied>
    );
  }

  return <AdminDashboard user={user} />;
}
