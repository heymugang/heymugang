"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AdminActivityLogs } from "@/components/admin-activity-logs";
import { HeymugangOffice } from "@/components/heymugang-office";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { SERVICE_LABELS, type AdminStats } from "@/lib/admin-types";
import { api, ApiError } from "@/lib/api";

type AdminTab = "dashboard" | "activity" | "members" | "settings";

const NAV_ITEMS: { id: AdminTab; label: string }[] = [
  { id: "dashboard", label: "대시보드" },
  { id: "activity", label: "접속 및 활동 이력" },
  { id: "members", label: "회원 관리" },
  { id: "settings", label: "서비스 설정" },
];

export function AdminDashboard({ email }: { email: string }) {
  const { unauthorized: onUnauthorized, logoutToHome: onLogout } = useAuthNavigation();
  const [activeTab, setActiveTab] = useState<AdminTab>("dashboard");
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [forbidden, setForbidden] = useState(false);
  const [error, setError] = useState("");
  const [loggingOut, setLoggingOut] = useState(false);
  const [mailUnread, setMailUnread] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadStats() {
      setLoading(true);
      setError("");
      setForbidden(false);
      try {
        const data = await api<AdminStats>("/admin/stats");
        if (active) setStats(data);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          onUnauthorized();
          return;
        }
        if (err instanceof ApiError && err.status === 403) {
          setForbidden(true);
        }
        setError(
          err instanceof Error
            ? err.message
            : "관리자 데이터를 불러오지 못했습니다."
        );
      } finally {
        if (active) setLoading(false);
      }
    }

    loadStats();
    return () => {
      active = false;
    };
  }, [onUnauthorized]);

  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    setError("");
    try {
      await api("/logout", {});
      onLogout();
    } catch (err) {
      setError(err instanceof Error ? err.message : "로그아웃 오류");
    } finally {
      setLoggingOut(false);
    }
  }

  return (
    <div className="flex flex-1 flex-col bg-background text-foreground">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-foreground/70 px-6 py-4">
        <h1 className="text-2xl font-semibold tracking-tight">
          heymugang ADMIN
        </h1>

        <div className="flex items-center gap-4">
          <Button
            asChild
            variant="outline"
            className="min-w-20 border-foreground/70 shadow-none"
          >
            <Link
              href="/"
              aria-disabled={loggingOut}
              className={loggingOut ? "pointer-events-none opacity-50" : undefined}
            >
              홈
            </Link>
          </Button>
          <span className="text-sm font-medium" title={email}>
            관리자님
          </span>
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
      </header>

      <div className="flex flex-1 flex-col md:flex-row">
        <aside className="flex flex-row gap-3 border-b border-foreground/70 p-4 md:w-60 md:flex-col md:gap-5 md:border-r md:border-b-0 md:p-6">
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
                {error || "관리자 계정만 관리자 페이지에 접근할 수 있습니다."}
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
                <div>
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

                  <div className="mt-10 grid max-w-5xl grid-cols-2 gap-4 lg:grid-cols-5">
                    {[
                      { label: "오늘 전체 방문자", value: stats?.today_total_visitors, note: "회원·게스트 전환 중복 제외" },
                      { label: "오늘 회원 방문자", value: stats?.today_member_visitors, note: "로그인 회원" },
                      { label: "오늘 게스트 방문자", value: stats?.today_guest_visitors, note: "게스트로 시작" },
                      { label: "오늘 비로그인 방문자", value: stats?.today_anonymous_visitors, note: "익명 방문자" },
                      { label: "전체 회원", value: stats?.total_members, note: "자동 집계" },
                    ].map((card) => (
                      <div
                        key={card.label}
                        className="flex flex-col items-center justify-center border border-foreground/70 bg-background px-4 py-6 text-center"
                      >
                        <span className="text-sm font-medium">{card.label}</span>
                        <span className="my-2 text-3xl font-bold tracking-tight">
                          {loading ? "…" : card.value !== undefined ? `${card.value}명` : "-"}
                        </span>
                        <span className="text-xs text-muted-foreground">{card.note}</span>
                      </div>
                    ))}
                  </div>
                  {stats && (
                    <p className="mt-2 text-xs text-muted-foreground">
                      기존 브라우저 기준 오늘 방문자 집계: {stats.today_visitors}명
                    </p>
                  )}

                  <section aria-labelledby="service-usage-title" className="mt-8 max-w-5xl">
                    <h3 id="service-usage-title" className="text-lg font-semibold">
                      서비스별 이용 횟수
                    </h3>
                    <div className="mt-3 overflow-x-auto border border-foreground/70">
                      <table className="w-full min-w-[420px] text-sm">
                        <thead className="bg-muted/60 text-left text-xs text-muted-foreground">
                          <tr>
                            <th scope="col" className="px-4 py-2.5 font-medium">서비스</th>
                            <th scope="col" className="px-4 py-2.5 text-right font-medium">오늘</th>
                            <th scope="col" className="px-4 py-2.5 text-right font-medium">최근 90일</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y">
                          {stats ? (
                            stats.service_usage.map((usage) => (
                              <tr key={usage.service}>
                                <td className="px-4 py-2.5">{SERVICE_LABELS[usage.service]}</td>
                                <td className="px-4 py-2.5 text-right tabular-nums">{usage.today_count}회</td>
                                <td className="px-4 py-2.5 text-right tabular-nums">{usage.retained_count}회</td>
                              </tr>
                            ))
                          ) : (
                            <tr>
                              <td colSpan={3} className="px-4 py-6 text-center text-muted-foreground">
                                {loading ? "불러오는 중…" : "-"}
                              </td>
                            </tr>
                          )}
                        </tbody>
                      </table>
                    </div>
                  </section>
                </div>
              )}

              {activeTab === "activity" && <AdminActivityLogs onUnauthorized={onUnauthorized} />}

              {activeTab === "members" && (
                <div className="max-w-4xl">
                  <h2 className="text-2xl font-semibold tracking-tight">
                    회원 관리
                  </h2>
                  <p className="mt-1 text-sm text-muted-foreground">
                    가입된 회원 목록과 권한을 관리하는 화면입니다.
                  </p>

                  <Card className="mt-6 border border-foreground/40 shadow-none">
                    <CardHeader className="border-b">
                      <CardTitle>회원 목록</CardTitle>
                      <CardDescription>
                        회원 조회 및 권한 변경 기능이 연결될 영역입니다.
                      </CardDescription>
                    </CardHeader>
                    <CardContent className="pt-4">
                      <div className="grid grid-cols-3 border-b pb-2 text-xs font-medium text-muted-foreground">
                        <span>이메일</span>
                        <span>권한</span>
                        <span>가입 상태</span>
                      </div>
                      <div className="py-10 text-center text-sm text-muted-foreground">
                        회원 관리 기능 준비 중입니다.
                      </div>
                    </CardContent>
                  </Card>
                </div>
              )}

              {activeTab === "settings" && (
                <div className="max-w-3xl">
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
