"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Info, RefreshCw } from "lucide-react";
import { PixelSprite } from "@/components/pixel-sprite";
import { Button } from "@/components/ui/button";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { api, ApiError } from "@/lib/api";
import { pixelFont } from "@/lib/pixel-font";
import type {
  SajuRequestItem,
  SajuRequestList,
  SajuRequestStatus,
  SajuRequestStatusUpdate,
} from "@/lib/saju-admin-types";

type StatusFilter = SajuRequestStatus | "all";

const STATUSES: SajuRequestStatus[] = ["processing", "completed", "failed"];

const STATUS_LABELS: Record<SajuRequestStatus, string> = {
  processing: "처리 중",
  completed: "완료",
  failed: "실패",
};

const STATUS_STYLES: Record<SajuRequestStatus, { dot: string; badge: string }> = {
  processing: {
    dot: "bg-amber-500",
    badge: "border-amber-600/40 bg-amber-400/15 text-amber-700 dark:text-amber-300",
  },
  completed: {
    dot: "bg-emerald-500",
    badge: "border-emerald-600/40 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  },
  failed: {
    dot: "bg-red-500",
    badge: "border-red-600/40 bg-red-500/15 text-red-700 dark:text-red-300",
  },
};

const dateFormat = new Intl.DateTimeFormat("ko-KR", {
  timeZone: "Asia/Seoul",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
});

function formatDate(value: string | null) {
  return value ? dateFormat.format(new Date(value)) : "-";
}

function RequestStatusBadge({ status }: { status: SajuRequestStatus }) {
  const style = STATUS_STYLES[status];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-semibold ${style.badge}`}>
      <span aria-hidden="true" className={`size-2 rounded-full ${style.dot}`} />
      {STATUS_LABELS[status]}
    </span>
  );
}

export function SajuAdminDashboard() {
  const { unauthorized: onUnauthorized } = useAuthNavigation();
  const [filter, setFilter] = useState<StatusFilter>("all");
  const [data, setData] = useState<SajuRequestList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    async function loadRequests() {
      setLoading(true);
      setError("");
      try {
        const query = filter === "all" ? "" : `?status=${filter}`;
        const result = await api<SajuRequestList>(`/admin/saju/requests${query}`);
        if (active) setData(result);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          onUnauthorized();
          return;
        }
        setError(err instanceof Error ? err.message : "사주 요청 현황을 불러오지 못했습니다.");
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadRequests();
    return () => {
      active = false;
    };
  }, [filter, reloadKey, onUnauthorized]);

  async function changeStatus(item: SajuRequestItem, status: SajuRequestStatus) {
    if (status === item.status) return;
    setUpdatingId(item.id);
    setError("");
    try {
      const body: SajuRequestStatusUpdate = { status };
      await api<SajuRequestItem>(`/admin/saju/requests/${item.id}/status`, body);
      setReloadKey((key) => key + 1);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onUnauthorized();
        return;
      }
      setError(err instanceof Error ? err.message : "처리 상태를 변경하지 못했습니다.");
    } finally {
      setUpdatingId(null);
    }
  }

  const summary = data?.summary;
  const tiles: { id: StatusFilter; label: string; count: number | undefined; dot: string }[] = [
    { id: "all", label: "전체 요청", count: summary?.total_count, dot: "bg-violet-500" },
    { id: "processing", label: STATUS_LABELS.processing, count: summary?.processing_count, dot: STATUS_STYLES.processing.dot },
    { id: "completed", label: STATUS_LABELS.completed, count: summary?.completed_count, dot: STATUS_STYLES.completed.dot },
    { id: "failed", label: STATUS_LABELS.failed, count: summary?.failed_count, dot: STATUS_STYLES.failed.dot },
  ];

  return (
    <div className="flex flex-1 flex-col bg-background text-foreground">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-foreground/70 px-6 py-4">
        <h1 className="text-2xl font-semibold tracking-tight">heymugang ADMIN</h1>
        <Button asChild variant="outline" className="border-foreground/70 shadow-none">
          <Link href="/admin/owner">
            <ArrowLeft aria-hidden="true" />
            관리자 대시보드
          </Link>
        </Button>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 p-6 md:p-10">
        <div className="flex flex-wrap items-center gap-4">
          <span
            aria-hidden="true"
            className="flex size-20 shrink-0 items-center justify-center overflow-hidden rounded-lg border-2 border-violet-500/40 bg-gradient-to-b from-[#2a2046] to-[#3a2a52] shadow-[3px_3px_0_0_oklch(0.7_0.15_295/0.5)]"
          >
            <PixelSprite agent="saju" className="size-[4.5rem] translate-y-1.5" />
          </span>
          <div className="grid gap-1">
            <p className={`${pixelFont.className} text-xs text-violet-700 dark:text-violet-200`}>HEYMUGANG OFFICE</p>
            <h2 className="text-2xl font-semibold tracking-tight">만수도령 · 사주 요청 관리</h2>
            <p className="text-sm text-muted-foreground">
              만수도령의 사주방 · AI 운세 해석 서비스의 요청 현황과 처리 상태를 관리합니다.
            </p>
          </div>
          <Button
            type="button"
            variant="outline"
            className="ml-auto border-foreground/70 shadow-none"
            onClick={() => setReloadKey((key) => key + 1)}
            disabled={loading}
          >
            <RefreshCw aria-hidden="true" className={loading ? "motion-safe:animate-spin" : undefined} />
            새로고침
          </Button>
        </div>

        <p className="mt-5 flex items-start gap-2 rounded-lg border border-dashed border-muted-foreground/40 bg-muted/50 px-3 py-2 text-xs text-muted-foreground">
          <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
          요청 ID, 요청 시간, 처리 상태, 완료 시간만 저장합니다. 이름·생년월일·태어난 시간·성별과 사주 결과는 저장하지 않습니다.
        </p>

        <ul aria-label="처리 상태별 요청 수" className="mt-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
          {tiles.map((tile) => (
            <li key={tile.id}>
              <button
                type="button"
                aria-pressed={filter === tile.id}
                onClick={() => setFilter(tile.id)}
                className="flex w-full flex-col gap-2 rounded-xl border-2 border-violet-500/25 bg-card p-4 text-left shadow-[3px_3px_0_0_oklch(0.7_0.15_295/0.35)] transition-all outline-none hover:-translate-y-0.5 hover:border-violet-500/70 focus-visible:border-violet-500 focus-visible:ring-3 focus-visible:ring-violet-500/30 aria-pressed:border-violet-500 aria-pressed:bg-violet-500/10 dark:bg-[#211a33]"
              >
                <span className="flex items-center gap-1.5 text-sm font-medium">
                  <span aria-hidden="true" className={`size-2 rounded-full ${tile.dot}`} />
                  {tile.label}
                </span>
                <span className="text-3xl font-bold tracking-tight">
                  {tile.count === undefined ? "…" : `${tile.count}건`}
                </span>
              </button>
            </li>
          ))}
        </ul>

        {error && (
          <p role="alert" className="mt-4 text-sm text-destructive">
            {error}
          </p>
        )}

        <section aria-labelledby="saju-request-table-title" className="mt-8">
          <div className="mb-3 flex items-baseline justify-between gap-2">
            <h3 id="saju-request-table-title" className="text-lg font-semibold">
              {filter === "all" ? "전체" : STATUS_LABELS[filter]} 요청 목록
            </h3>
            <span className="text-xs text-muted-foreground">최근 100건 · 한국 시간 기준</span>
          </div>
          <div className="overflow-x-auto rounded-xl border border-foreground/30">
            <table className="w-full min-w-[640px] text-sm">
              <thead className="bg-muted/60 text-left text-xs text-muted-foreground">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-medium">요청 ID</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">요청 시간</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">처리 상태</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">완료 시간</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">상태 변경</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {data && data.items.length > 0 ? (
                  data.items.map((item) => (
                    <tr key={item.id}>
                      <td className="px-4 py-2.5 font-mono text-xs" title={item.id}>
                        {item.id.slice(0, 8)}
                      </td>
                      <td className="px-4 py-2.5 tabular-nums">{formatDate(item.requested_at)}</td>
                      <td className="px-4 py-2.5">
                        <RequestStatusBadge status={item.status} />
                      </td>
                      <td className="px-4 py-2.5 tabular-nums">{formatDate(item.completed_at)}</td>
                      <td className="px-4 py-2.5">
                        <select
                          aria-label={`요청 ${item.id.slice(0, 8)} 처리 상태 변경`}
                          value={item.status}
                          disabled={updatingId !== null}
                          onChange={(event) => void changeStatus(item, event.target.value as SajuRequestStatus)}
                          className="h-8 rounded-md border border-input bg-background px-2 text-sm text-foreground disabled:opacity-50"
                        >
                          {STATUSES.map((status) => (
                            <option key={status} value={status}>
                              {STATUS_LABELS[status]}
                            </option>
                          ))}
                        </select>
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={5} className="px-4 py-10 text-center text-sm text-muted-foreground">
                      {loading ? "요청 현황을 불러오는 중…" : data ? "표시할 사주 요청이 없습니다." : "-"}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </main>
    </div>
  );
}
