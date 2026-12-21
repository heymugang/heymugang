import type { ReactNode } from "react";
import { PixelSprite } from "@/components/pixel-sprite";
import { STATUS_LABELS, STATUS_STYLES } from "@/lib/office-agents";
import type { AgentId, AgentStatus } from "@/lib/office-types";

type OfficeAgentCardProps = {
  agent: AgentId;
  name: string;
  role: string;
  /** 상태 배지 대신 표시할 배지(CEO 만수의 우편함 배지 등) */
  badge?: ReactNode;
  status?: AgentStatus;
  isMock: boolean;
  /** 카드 오른쪽 위 알림(새 메일 등) */
  notice?: ReactNode;
  /** true: 팝업 대신 다른 페이지로 이동(만수도령 → 사주 요청 관리) */
  navigates?: boolean;
  onClick: () => void;
};

export function StatusBadge({ status }: { status: AgentStatus }) {
  const style = STATUS_STYLES[status];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-semibold ${style.badge}`}>
      <span aria-hidden="true" className={`size-2 rounded-full ${style.dot}`} />
      {STATUS_LABELS[status]}
    </span>
  );
}

export function OfficeAgentCard({ agent, name, role, badge, status, isMock, notice, navigates, onClick }: OfficeAgentCardProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-haspopup={navigates ? undefined : "dialog"}
      className="group relative flex w-full items-center gap-3 rounded-xl border-2 border-violet-500/25 bg-card p-3 text-left shadow-[3px_3px_0_0_oklch(0.7_0.15_295/0.35)] transition-all outline-none hover:-translate-y-0.5 hover:border-violet-500/70 hover:shadow-[4px_4px_0_0_oklch(0.7_0.15_295/0.7)] focus-visible:border-violet-500 focus-visible:ring-3 focus-visible:ring-violet-500/30 dark:bg-[#211a33]"
    >
      <span
        aria-hidden="true"
        className="flex size-16 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-gradient-to-b from-[#2a2046] to-[#3a2a52] sm:size-[4.5rem]"
      >
        <PixelSprite agent={agent} className="size-14 translate-y-1 sm:size-16" />
      </span>
      <span aria-hidden="true" className="h-12 w-px shrink-0 bg-border" />
      <span className="flex min-w-0 flex-1 flex-col gap-1.5">
        <span className="flex items-center gap-2">
          <span className="truncate text-base font-bold tracking-tight">{name}</span>
          {isMock ? (
            <span className="shrink-0 rounded border border-dashed border-muted-foreground/50 px-1 text-[10px] text-muted-foreground">
              임시
            </span>
          ) : (
            <span className="shrink-0 rounded border border-amber-500/50 bg-amber-400/15 px-1 text-[10px] font-semibold text-amber-700 dark:text-amber-300">
              실시간
            </span>
          )}
        </span>
        <span className="truncate text-xs text-muted-foreground">{role}</span>
        <span>{badge ?? (status && <StatusBadge status={status} />)}</span>
      </span>
      {notice && <span className="absolute -top-2 -right-2">{notice}</span>}
    </button>
  );
}
