"use client";

import Link from "next/link";
import { LoginPanel } from "@/components/login-panel";
import { OwnerAccessGate } from "@/components/owner-access-gate";
import { SajuAdminDashboard } from "@/components/saju-admin-dashboard";
import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/store/auth-store";

// 만수도령 사주 요청 관리. 최고관리자(OWNER) 전용이며, 실제 권한 검증은 FastAPI require_owner 가 합니다.
export default function SajuAdminPage() {
  const user = useAuthStore((state) => state.user);

  if (!user) return <LoginPanel />;

  if (user.role !== "owner") {
    return (
      <div className="flex flex-1 flex-col items-center justify-center bg-background p-6 text-center">
        <h1 className="text-xl font-semibold">접근 권한이 없습니다</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          최고관리자 계정으로 로그인해야 사주 요청 관리 페이지에 접근할 수 있습니다.
        </p>
        <div className="mt-5 flex gap-3">
          <Button asChild variant="outline">
            <Link href="/">홈으로 이동</Link>
          </Button>
          <Button asChild>
            <Link href="/saju">만수도령의 사주방으로 이동</Link>
          </Button>
        </div>
      </div>
    );
  }

  return (
    <OwnerAccessGate returnTo="saju">
      <SajuAdminDashboard />
    </OwnerAccessGate>
  );
}
