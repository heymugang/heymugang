"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Info, Mail } from "lucide-react";
import { OfficeAgentCard, StatusBadge } from "@/components/office-agent-card";
import { OfficeAgentDialog } from "@/components/office-agent-dialog";
import { OfficeMailbox } from "@/components/office-mailbox";
import { OwnerOfficeScene } from "@/components/owner-office-scene";
import { api, ApiError } from "@/lib/api";
import { CEO_MANSU, OFFICE_AGENTS, STATUS_LABELS } from "@/lib/office-agents";
import type { AgentStatus, MailboxUnreadCount, OfficeAgent } from "@/lib/office-types";
import { pixelFont } from "@/lib/pixel-font";

const UNREAD_POLL_MS = 60_000;
const STATUS_ORDER: AgentStatus[] = ["working", "idle", "error", "done"];

type MailState =
  | { kind: "loading" }
  | { kind: "ready"; unread: number }
  | { kind: "error"; message: string };

type HeymugangOfficeProps = {
  onUnreadCountChange?: (count: number) => void;
  onUnauthorized: () => void;
};

const SAJU_ADMIN_PATH = "/admin/saju";

export function HeymugangOffice({ onUnreadCountChange, onUnauthorized }: HeymugangOfficeProps) {
  const router = useRouter();
  const [selectedAgent, setSelectedAgent] = useState<OfficeAgent | null>(null);
  const [mailboxOpen, setMailboxOpen] = useState(false);
  const [mail, setMail] = useState<MailState>({ kind: "loading" });

  const updateUnread = useCallback(
    (count: number) => {
      setMail({ kind: "ready", unread: count });
      onUnreadCountChange?.(count);
    },
    [onUnreadCountChange],
  );

  // 새 메일 알림 배지: 읽지 않은 문의 수를 주기적으로 확인합니다(화면이 보일 때만).
  useEffect(() => {
    let active = true;

    async function loadUnread() {
      if (document.visibilityState === "hidden") return;
      try {
        const data = await api<MailboxUnreadCount>("/admin/mailbox/unread-count");
        if (active) updateUnread(data.unread_count);
      } catch (error) {
        if (!active) return;
        if (error instanceof ApiError && error.status === 401) {
          onUnauthorized();
          return;
        }
        setMail({
          kind: "error",
          message: error instanceof Error ? error.message : "우편함 상태를 확인하지 못했습니다.",
        });
      }
    }

    void loadUnread();
    const timer = window.setInterval(() => void loadUnread(), UNREAD_POLL_MS);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [updateUnread, onUnauthorized]);

  const unread = mail.kind === "ready" ? mail.unread : 0;

  const mansuBadge =
    mail.kind === "error" ? (
      <StatusBadge status="error" />
    ) : (
      <span className="inline-flex items-center gap-1.5 rounded-md border border-violet-600/40 bg-violet-500/15 px-2 py-0.5 text-xs font-semibold text-violet-700 dark:text-violet-300">
        <Mail className="size-3.5" aria-hidden="true" />
        {mail.kind === "loading" ? "우편함 확인 중" : unread > 0 ? `새 메일 ${unread}통` : "우편함"}
      </span>
    );

  return (
    <section aria-labelledby="heymugang-office-title" className="w-full max-w-6xl">
      <div className="mb-4 flex items-center gap-3">
        <span aria-hidden="true" className="h-6 w-1.5 bg-violet-500" />
        <h3
          id="heymugang-office-title"
          className={`${pixelFont.className} text-sm tracking-tight text-violet-700 sm:text-base dark:text-violet-200`}
        >
          HEYMUGANG OFFICE
        </h3>
        <span aria-hidden="true" className="h-px flex-1 bg-violet-500/30" />
        {unread > 0 && (
          <button
            type="button"
            onClick={() => setMailboxOpen(true)}
            className="inline-flex items-center gap-1 rounded-full bg-red-500 px-2.5 py-1 text-xs font-bold text-white shadow-sm hover:bg-red-600"
          >
            <Mail className="size-3.5" aria-hidden="true" />
            새 메일 {unread}
          </button>
        )}
      </div>

      <div className="relative aspect-[1671/941] overflow-hidden rounded-xl border-2 border-violet-500/40 bg-[#1d1830] shadow-[4px_4px_0_0_oklch(0.7_0.15_295/0.5)]">
        <OwnerOfficeScene
          unreadCount={unread}
          onMailboxClick={() => setMailboxOpen(true)}
          onSajuClick={() => router.push(SAJU_ADMIN_PATH)}
          onAgentClick={setSelectedAgent}
        />
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 text-xs text-muted-foreground">
        <p className="flex items-center gap-1.5">
          <Info className="size-3.5 shrink-0" aria-hidden="true" />
          <span>
            에이전트 상태는 <strong className="font-semibold text-foreground">임시(Mock) 데이터</strong>입니다. CEO 만수의
            우편함과 만수도령의 사주 요청 관리만 <strong className="font-semibold text-foreground">실시간</strong>으로
            연동됩니다.
          </span>
        </p>
        <ul aria-label="상태 색상 안내" className="flex flex-wrap gap-3">
          {STATUS_ORDER.map((status) => (
            <li key={status} className="flex items-center gap-1">
              <span
                aria-hidden="true"
                className={`size-2 rounded-full ${
                  { working: "bg-emerald-500", idle: "bg-violet-500", error: "bg-red-500", done: "bg-sky-500" }[status]
                }`}
              />
              {STATUS_LABELS[status]}
            </li>
          ))}
        </ul>
      </div>

      <ul className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {OFFICE_AGENTS.map((agent) => (
          <li key={agent.id}>
            <OfficeAgentCard
              agent={agent.id}
              name={agent.name}
              role={agent.role}
              status={agent.status}
              isMock={agent.is_mock}
              navigates={agent.id === "saju"}
              onClick={() => (agent.id === "saju" ? router.push(SAJU_ADMIN_PATH) : setSelectedAgent(agent))}
            />
          </li>
        ))}
        <li>
          <OfficeAgentCard
            agent={CEO_MANSU.id}
            name={CEO_MANSU.name}
            role={`${CEO_MANSU.role} · 우편함 관리`}
            badge={mansuBadge}
            isMock={CEO_MANSU.is_mock}
            onClick={() => setMailboxOpen(true)}
            notice={
              unread > 0 ? (
                <span className="relative flex">
                  <span className="absolute inline-flex size-full rounded-full bg-red-400 opacity-75 motion-safe:animate-ping" />
                  <span className="relative inline-flex min-w-6 items-center justify-center rounded-full bg-red-500 px-1.5 py-0.5 text-[11px] font-bold text-white">
                    {unread > 99 ? "99+" : unread}
                    <span className="sr-only">통의 읽지 않은 메일</span>
                  </span>
                </span>
              ) : undefined
            }
          />
          {mail.kind === "error" && (
            <p role="alert" className="mt-1.5 text-xs text-destructive">
              {mail.message}
            </p>
          )}
        </li>
      </ul>

      <OfficeAgentDialog agent={selectedAgent} onClose={() => setSelectedAgent(null)} />
      <OfficeMailbox
        open={mailboxOpen}
        onOpenChange={setMailboxOpen}
        onUnreadCountChange={updateUnread}
        onUnauthorized={onUnauthorized}
      />
    </section>
  );
}
