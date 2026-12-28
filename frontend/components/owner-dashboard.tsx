"use client";

import { useState } from "react";
import Link from "next/link";
import { KeyRound, Users } from "lucide-react";
import { AdminActivityLogs } from "@/components/admin-activity-logs";
import { AdminHeader } from "@/components/admin-header";
import { AdminStatsPanel } from "@/components/admin-stats-panel";
import { HeymugangOffice } from "@/components/heymugang-office";
import { MemberManagement } from "@/components/member-management";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAdminStats } from "@/hooks/use-admin-stats";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { OWNER_OTP_PATH, TEAM_ADMIN_PATH } from "@/lib/home-path";
import type { AuthUser } from "@/store/auth-store";

type AdminTab = "dashboard" | "activity" | "members" | "settings";

const NAV_ITEMS: { id: AdminTab; label: string }[] = [
  { id: "dashboard", label: "대시보드" },
  { id: "activity", label: "접속 및 활동 이력" },
  { id: "members", label: "회원 관리" },
  { id: "settings", label: "서비스 설정" },
];

/** OWNER 전용 관리자 화면. 백엔드도 회원·활동 이력·우편함·사주 요청 API 를 require_owner 로 막습니다. */
export function OwnerDashboard({ user }: { user: AuthUser }) {
  const { unauthorized: onUnauthorized } = useAuthNavigation();
  const { stats, loading, forbidden, error } = useAdminStats(onUnauthorized);
  const [activeTab, setActiveTab] = useState<AdminTab>("dashboard");
  const [mailUnread, setMailUnread] = useState(0);

  return (
    <div className="flex flex-1 flex-col bg-background text-foreground">
      <AdminHeader title="heymugang ADMIN" user={user}>
        <Button asChild variant="outline" className="border-violet-500/60 shadow-none dark:border-violet-400/60">
          <Link href={TEAM_ADMIN_PATH}>
            <Users aria-hidden="true" />
            팀원용 관리자 페이지
          </Link>
        </Button>
        <Button asChild variant="outline" className="shadow-none">
          <Link href={OWNER_OTP_PATH}>
            <KeyRound aria-hidden="true" />
            Google OTP 관리
          </Link>
        </Button>
      </AdminHeader>

      <div className="flex flex-1 flex-col md:flex-row">
        <aside className="flex flex-row flex-wrap gap-3 border-b border-foreground/70 p-4 md:w-60 md:flex-col md:flex-nowrap md:gap-5 md:border-r md:border-b-0 md:p-6">
          {NAV_ITEMS.map((item) => {
            const isActive = activeTab === item.id;
            return (
              <Button
                key={item.id}
                type="button"
                variant={isActive ? "secondary" : "outline"}
                className="flex-1 justify-center border-foreground/70 py-5 text-sm font-medium shadow-none md:w-full md:flex-none"
                onClick={() => setActiveTab(item.id)}
              >
                {item.label}
                {item.id === "dashboard" && mailUnread > 0 && (
                  <span className="rounded-full bg-red-500 px-1.5 text-[11px] font-bold text-white">
                    {mailUnread > 99 ? "99+" : mailUnread}
                    <span className="sr-only">통의 새 메일</span>
                  </span>
                )}
              </Button>
            );
          })}
        </aside>

        <main className="flex-1 p-6 md:p-10">
          {forbidden ? (
            <div className="max-w-lg rounded-lg border border-destructive/40 bg-destructive/5 p-6">
              <h2 className="text-lg font-semibold text-destructive">
                접근 권한 없음
              </h2>
              <p className="mt-2 text-sm text-muted-foreground">
                {error || "최고관리자만 이 페이지에 접근할 수 있습니다."}
              </p>
              <div className="mt-4 flex gap-2">
                <Button asChild variant="outline">
                  <Link href="/">메인으로 이동</Link>
                </Button>
              </div>
            </div>
          ) : (
            <>
              {activeTab === "dashboard" && (
                <div className="mx-auto w-full max-w-6xl">
                  <h2 className="text-2xl font-semibold tracking-tight">
                    대시보드
                  </h2>
                  <p className="mt-1 text-sm text-muted-foreground">
                    서비스 운영 현황을 확인하세요.
                  </p>

                  {error && (
                    <p role="alert" className="mt-4 text-sm text-destructive">
                      {error}
                    </p>
                  )}

                  <div className="mt-8">
                    <HeymugangOffice
                      onUnreadCountChange={setMailUnread}
                      onUnauthorized={onUnauthorized}
                    />
                  </div>

                  <div className="*:max-w-none">
                    <AdminStatsPanel stats={stats} loading={loading} />
                  </div>
                </div>
              )}

              {activeTab === "activity" && <AdminActivityLogs onUnauthorized={onUnauthorized} />}

              {activeTab === "members" && <MemberManagement onUnauthorized={onUnauthorized} />}

              {activeTab === "settings" && (
                <div className="mx-auto w-full max-w-6xl">
                  <h2 className="text-2xl font-semibold tracking-tight">
                    서비스 설정
                  </h2>
                  <p className="mt-1 text-sm text-muted-foreground">
                    헤이무강 서비스 기본 정보와 운영 설정을 구성하는 화면입니다.
                  </p>

                  <Card className="mt-6 border border-foreground/40 shadow-none">
                    <CardHeader className="border-b">
                      <CardTitle>기본 운영 설정</CardTitle>
                      <CardDescription>
                        서비스 설정 저장 기능이 연결될 영역입니다.
                      </CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4 pt-4 text-sm">
                      <div className="flex items-center justify-between border-b pb-3">
                        <div>
                          <p className="font-medium">서비스 이름</p>
                          <p className="text-xs text-muted-foreground">
                            사용자에게 표시되는 서비스 타이틀
                          </p>
                        </div>
                        <span className="rounded-md border px-3 py-1 text-muted-foreground">
                          heymugang
                        </span>
                      </div>
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="font-medium">서비스 상태</p>
                          <p className="text-xs text-muted-foreground">
                            현재 운영 상태 표시
                          </p>
                        </div>
                        <span className="rounded-md border px-3 py-1 text-muted-foreground">
                          정상 운영
                        </span>
                      </div>
                    </CardContent>
                  </Card>
                </div>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
