"use client";

import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import { AccessDenied } from "@/components/access-denied";
import { AdminHeader } from "@/components/admin-header";
import { AdminStatsPanel } from "@/components/admin-stats-panel";
import { TeamOffice } from "@/components/team-office";
import { Button } from "@/components/ui/button";
import { useAdminStats } from "@/hooks/use-admin-stats";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { OWNER_ADMIN_PATH } from "@/lib/home-path";
import type { AuthUser } from "@/store/auth-store";

/** 팀(ADMIN) 공용 관리자 화면. OWNER 전용 기능과 회원 개인정보는 두지 않습니다. */
export function AdminDashboard({ user }: { user: AuthUser }) {
  const { unauthorized } = useAuthNavigation();
  const { stats, loading, forbidden, error } = useAdminStats(unauthorized);

  if (forbidden) return <AccessDenied message={error} />;

  return (
    <div className="flex flex-1 flex-col bg-background text-foreground">
      <AdminHeader title="heymugang TEAM" user={user}>
        {user.role === "owner" && (
          <Button asChild variant="outline" className="border-violet-500/60 shadow-none dark:border-violet-400/60">
            <Link href={OWNER_ADMIN_PATH}>
              <ShieldCheck aria-hidden="true" />
              OWNER 관리자 페이지
            </Link>
          </Button>
        )}
      </AdminHeader>

      <main className="mx-auto w-full max-w-[1196px] flex-1 p-6 md:p-10">
        {error && (
          <p role="alert" className="mb-4 text-sm text-destructive">
            {error}
          </p>
        )}
        <TeamOffice />
        <AdminStatsPanel stats={stats} loading={loading} />
      </main>
    </div>
  );
}
