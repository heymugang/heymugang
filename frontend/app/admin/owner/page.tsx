"use client";

import Link from "next/link";
import { AccessDenied } from "@/components/access-denied";
import { LoginPanel } from "@/components/login-panel";
import { OwnerAccessGate } from "@/components/owner-access-gate";
import { OwnerDashboard } from "@/components/owner-dashboard";
import { Button } from "@/components/ui/button";
import { TEAM_ADMIN_PATH } from "@/lib/home-path";
import { useAuthStore } from "@/store/auth-store";

// 최고관리자(OWNER) 전용 관리자 페이지. 실제 권한 검증은 FastAPI require_owner 가 합니다.
export default function OwnerAdminPage() {
  const user = useAuthStore((state) => state.user);

  if (!user) return <LoginPanel />;

  if (user.role !== "owner") {
    return (
      <AccessDenied message="최고관리자 계정으로 로그인해야 이 페이지에 접근할 수 있습니다.">
        {user.is_admin && (
          <Button asChild>
            <Link href={TEAM_ADMIN_PATH}>팀원용 관리자 페이지로 이동</Link>
          </Button>
        )}
      </AccessDenied>
    );
  }

  return (
    <OwnerAccessGate returnTo="owner">
      <OwnerDashboard user={user} />
    </OwnerAccessGate>
  );
}
