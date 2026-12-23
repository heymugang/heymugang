"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Building2, Crown, LogOut } from "lucide-react";
import { PasswordChangeForm } from "@/components/password-change-form";
import { CharacterSprite } from "@/components/pixel-sprite";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { api, ApiError } from "@/lib/api";
import { OWNER_ADMIN_PATH, TEAM_ADMIN_PATH } from "@/lib/home-path";
import { logout } from "@/lib/logout";
import { ROLE_LABELS } from "@/lib/member-types";
import { ACTIVITY_LABELS, SERVICE_LABELS, type MyPage as MyPageData } from "@/lib/mypage-types";

const DATE_TIME = new Intl.DateTimeFormat("ko-KR", { dateStyle: "medium", timeStyle: "short" });

function formatTime(value: string | null): string {
  if (!value) return "기록 없음";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "기록 없음" : DATE_TIME.format(date);
}

/** 마이페이지: 로그인한 회원 본인의 정보·이용 내역만 보여 줍니다(GET /mypage). */
export function MyPage() {
  const { unauthorized, logoutToHome } = useAuthNavigation();
  const [data, setData] = useState<MyPageData | null>(null);
  const [error, setError] = useState("");
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState("");

  useEffect(() => {
    let active = true;
    api<MyPageData>("/mypage")
      .then((result) => {
        if (active) setData(result);
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          unauthorized();
          return;
        }
        setError(err instanceof Error ? err.message : "마이페이지를 불러오지 못했습니다.");
      });
    return () => {
      active = false;
    };
  }, [unauthorized]);

  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    setLogoutError("");
    try {
      await logout();
      logoutToHome();
    } catch (err) {
      setLogoutError(err instanceof Error ? err.message : "로그아웃하지 못했습니다.");
    } finally {
      setLoggingOut(false);
    }
  }

  return (
    <main className="flex flex-1 justify-center bg-muted px-4 py-6 sm:px-6 sm:py-10">
      <div className="flex w-full max-w-4xl flex-col gap-6">
        <h1 className="text-2xl font-semibold tracking-tight">마이페이지</h1>

        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        {!data && !error && (
          <p role="status" className="text-sm text-muted-foreground">
            내 정보를 불러오는 중…
          </p>
        )}

        {data && (
          <>
            <Card>
              <CardContent className="flex flex-col gap-6 sm:flex-row sm:items-center">
                <div className="flex min-w-0 flex-1 items-center gap-4">
                  <div className="flex size-20 shrink-0 items-center justify-center rounded-2xl border border-border bg-background">
                    {data.character_key ? (
                      <CharacterSprite character={data.character_key} className="size-16" />
                    ) : (
                      <span aria-hidden="true" className="text-3xl">🙂</span>
                    )}
                  </div>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="truncate text-xl font-semibold">{data.display_name}</p>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          data.role === "user" ? "bg-secondary text-secondary-foreground" : "bg-primary text-primary-foreground"
                        }`}
                      >
                        {ROLE_LABELS[data.role]}
                      </span>
                    </div>
                    <p className="truncate text-sm text-muted-foreground">{data.email}</p>
                  </div>
                </div>
                <dl className="grid shrink-0 grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
                  <dt className="text-muted-foreground">가입일</dt>
                  <dd>{formatTime(data.created_at)}</dd>
                  <dt className="text-muted-foreground">마지막 로그인</dt>
                  <dd>{formatTime(data.last_sign_in_at)}</dd>
                </dl>
              </CardContent>
            </Card>

            <div className="flex flex-wrap gap-2">
              {data.role === "owner" && (
                <Button asChild>
                  <Link href={OWNER_ADMIN_PATH}>
                    <Crown aria-hidden="true" />
                    OWNER 관리자실
                  </Link>
                </Button>
              )}
              {(data.role === "owner" || data.role === "admin") && (
                <Button asChild variant={data.role === "owner" ? "outline" : "default"}>
                  <Link href={TEAM_ADMIN_PATH}>
                    <Building2 aria-hidden="true" />
                    팀원 OFFICE
                  </Link>
                </Button>
              )}
              <Button type="button" variant="outline" onClick={handleLogout} disabled={loggingOut}>
                <LogOut aria-hidden="true" />
                {loggingOut ? "로그아웃 중…" : "로그아웃"}
              </Button>
            </div>
            {logoutError && (
              <p role="alert" className="-mt-4 text-sm text-destructive">
                {logoutError}
              </p>
            )}

            <div className="grid gap-6 lg:grid-cols-[1fr_minmax(0,22rem)]">
              <div className="flex min-w-0 flex-col gap-6">
                <Card>
                  <CardHeader>
                    <CardTitle>
                      <h2>서비스별 이용 내역</h2>
                    </CardTitle>
                    <CardDescription>내 계정으로 이용한 기록만 집계합니다.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    {data.usage_available ? (
                      <div className="overflow-x-auto">
                        <table className="w-full text-sm">
                          <thead>
                            <tr className="border-b border-border text-left text-muted-foreground">
                              <th scope="col" className="py-2 pr-3 font-medium">서비스</th>
                              <th scope="col" className="py-2 pr-3 text-right font-medium">기능 사용</th>
                              <th scope="col" className="py-2 pr-3 text-right font-medium">화면 방문</th>
                              <th scope="col" className="hidden py-2 font-medium sm:table-cell">최근 이용</th>
                            </tr>
                          </thead>
                          <tbody>
                            {data.services.map((item) => (
                              <tr key={item.service} className="border-b border-border/60 last:border-0">
                                <th scope="row" className="py-2 pr-3 text-left font-medium">{SERVICE_LABELS[item.service]}</th>
                                <td className="py-2 pr-3 text-right tabular-nums">{item.use_count}</td>
                                <td className="py-2 pr-3 text-right tabular-nums">{item.view_count}</td>
                                <td className="hidden py-2 whitespace-nowrap text-muted-foreground sm:table-cell">
                                  {item.last_used_at ? formatTime(item.last_used_at) : "-"}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="text-sm text-muted-foreground">이용 내역을 아직 확인할 수 없습니다.</p>
                    )}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>
                      <h2>최근 활동</h2>
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    {data.usage_available && data.recent_activities.length > 0 ? (
                      <ul className="flex flex-col divide-y divide-border/60 text-sm">
                        {data.recent_activities.map((item, index) => (
                          <li key={`${item.occurred_at}-${index}`} className="flex flex-wrap justify-between gap-x-4 py-2">
                            <span>
                              {item.activity_type === "login"
                                ? ACTIVITY_LABELS.login
                                : `${SERVICE_LABELS[item.service]} · ${ACTIVITY_LABELS[item.activity_type]}`}
                            </span>
                            <span className="text-muted-foreground">{formatTime(item.occurred_at)}</span>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-sm text-muted-foreground">최근 활동이 없습니다.</p>
                    )}
                  </CardContent>
                </Card>
              </div>

              <PasswordChangeForm embedded />
            </div>
          </>
        )}
      </div>
    </main>
  );
}
