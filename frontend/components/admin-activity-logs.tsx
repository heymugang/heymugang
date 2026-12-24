"use client";

import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, ApiError } from "@/lib/api";
import {
  ACTIVITY_TYPE_LABELS,
  ACTOR_TYPE_LABELS,
  SERVICE_LABELS,
  formatKst,
  todayKst,
  type ActivityLogList,
  type ActivitySort,
  type ActorType,
  type ServiceName,
} from "@/lib/admin-types";

const PAGE_SIZE = 50;
const ACTOR_TYPES: ActorType[] = ["member", "guest", "visitor"];
const SERVICES: ServiceName[] = ["home", "titanic", "saju", "cctv", "chat", "feature", "auth", "admin", "other"];

const ACTOR_BADGES: Record<ActorType, string> = {
  member: "border-emerald-600/40 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  guest: "border-amber-600/40 bg-amber-400/15 text-amber-700 dark:text-amber-300",
  visitor: "border-slate-500/40 bg-slate-500/10 text-slate-700 dark:text-slate-300",
};

const controlClass = "h-9 rounded-md border border-foreground/40 bg-background px-2.5 text-sm text-foreground";

type Filters = {
  date: string;
  actorType: ActorType | "";
  service: ServiceName | "";
  sort: ActivitySort;
};

export function AdminActivityLogs({ onUnauthorized }: { onUnauthorized: () => void }) {
  const [filters, setFilters] = useState<Filters>(() => ({ date: todayKst(), actorType: "", service: "", sort: "newest" }));
  const [offset, setOffset] = useState(0);
  const [reloadKey, setReloadKey] = useState(0);
  const [data, setData] = useState<ActivityLogList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function loadLogs() {
      setLoading(true);
      setError("");
      const params = new URLSearchParams({ sort: filters.sort, limit: String(PAGE_SIZE), offset: String(offset) });
      if (filters.date) params.set("date", filters.date);
      if (filters.actorType) params.set("actor_type", filters.actorType);
      if (filters.service) params.set("service", filters.service);
      try {
        const result = await api<ActivityLogList>(`/admin/activity-logs?${params.toString()}`);
        if (active) setData(result);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          onUnauthorized();
          return;
        }
        setError(err instanceof Error ? err.message : "접속 및 활동 이력을 불러오지 못했습니다.");
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadLogs();
    return () => {
      active = false;
    };
  }, [filters, offset, reloadKey, onUnauthorized]);

  function updateFilter<K extends keyof Filters>(key: K, value: Filters[K]) {
    setFilters((current) => ({ ...current, [key]: value }));
    setOffset(0);
  }

  const total = data?.total_count ?? 0;
  const pageStart = total === 0 ? 0 : offset + 1;
  const pageEnd = Math.min(offset + PAGE_SIZE, total);

  return (
    <div className="mx-auto w-full max-w-6xl">
      <h2 className="text-2xl font-semibold tracking-tight">접속 및 활동 이력</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        사용자 식별 번호는 가명 처리된 값이며, 이름·이메일·IP·입력 내용은 기록하지 않습니다. 시간은 한국 시간(KST) 기준이고 로그는 90일간
        보관됩니다.
      </p>

      <div className="mt-6 flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-xs font-medium">
          날짜
          <input
            type="date"
            value={filters.date}
            onChange={(event) => updateFilter("date", event.target.value)}
            className={controlClass}
          />
        </label>
        <label className="grid gap-1 text-xs font-medium">
          사용자 유형
          <select
            value={filters.actorType}
            onChange={(event) => updateFilter("actorType", event.target.value as Filters["actorType"])}
            className={controlClass}
          >
            <option value="">전체</option>
            {ACTOR_TYPES.map((type) => (
              <option key={type} value={type}>
                {ACTOR_TYPE_LABELS[type]}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-xs font-medium">
          서비스
          <select
            value={filters.service}
            onChange={(event) => updateFilter("service", event.target.value as Filters["service"])}
            className={controlClass}
          >
            <option value="">전체</option>
            {SERVICES.map((service) => (
              <option key={service} value={service}>
                {SERVICE_LABELS[service]}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-xs font-medium">
          정렬
          <select
            value={filters.sort}
            onChange={(event) => updateFilter("sort", event.target.value as ActivitySort)}
            className={controlClass}
          >
            <option value="newest">최신순</option>
            <option value="oldest">오래된순</option>
          </select>
        </label>
        <Button
          type="button"
          variant="outline"
          className="h-9 border-foreground/70 shadow-none"
          onClick={() => updateFilter("date", "")}
          disabled={!filters.date}
        >
          전체 기간
        </Button>
        <Button
          type="button"
          variant="outline"
          className="ml-auto h-9 border-foreground/70 shadow-none"
          onClick={() => setReloadKey((key) => key + 1)}
          disabled={loading}
        >
          <RefreshCw aria-hidden="true" className={loading ? "motion-safe:animate-spin" : undefined} />
          새로고침
        </Button>
      </div>

      {error && (
        <p role="alert" className="mt-4 text-sm text-destructive">
          {error}
        </p>
      )}

      <div className="mt-4 overflow-x-auto border border-foreground/40">
        <table className="w-full min-w-[760px] text-sm">
          <thead className="bg-muted/60 text-left text-xs text-muted-foreground">
            <tr>
              <th scope="col" className="px-3 py-2.5 font-medium">사용자 식별 번호</th>
              <th scope="col" className="px-3 py-2.5 font-medium">구분</th>
              <th scope="col" className="px-3 py-2.5 font-medium">접속 일시</th>
              <th scope="col" className="px-3 py-2.5 font-medium">이용 서비스</th>
              <th scope="col" className="px-3 py-2.5 font-medium">활동 유형</th>
              <th scope="col" className="px-3 py-2.5 font-medium">활동 시간</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {data && data.items.length > 0 ? (
              data.items.map((item) => (
                <tr key={item.id}>
                  <td className="px-3 py-2 font-mono text-xs">{item.actor_key}</td>
                  <td className="px-3 py-2">
                    <span className={`inline-flex rounded-md border px-2 py-0.5 text-xs font-semibold ${ACTOR_BADGES[item.actor_type]}`}>
                      {ACTOR_TYPE_LABELS[item.actor_type]}
                    </span>
                  </td>
                  <td className="px-3 py-2 tabular-nums">{formatKst(item.first_seen_at)}</td>
                  <td className="px-3 py-2">{SERVICE_LABELS[item.service]}</td>
                  <td className="px-3 py-2">{ACTIVITY_TYPE_LABELS[item.activity_type]}</td>
                  <td className="px-3 py-2 tabular-nums">{formatKst(item.occurred_at)}</td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={6} className="px-3 py-10 text-center text-sm text-muted-foreground">
                  {loading ? "접속 및 활동 이력을 불러오는 중…" : data ? "조건에 맞는 활동 이력이 없습니다." : "-"}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="mt-3 flex items-center justify-between gap-3 text-xs text-muted-foreground">
        <span>
          전체 {total}건 중 {pageStart}–{pageEnd}
        </span>
        <div className="flex gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setOffset((value) => Math.max(0, value - PAGE_SIZE))}
            disabled={loading || offset === 0}
          >
            <ChevronLeft aria-hidden="true" />
            이전
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setOffset((value) => value + PAGE_SIZE)}
            disabled={loading || offset + PAGE_SIZE >= total}
          >
            다음
            <ChevronRight aria-hidden="true" />
          </Button>
        </div>
      </div>
    </div>
  );
}
