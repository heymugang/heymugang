"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api, ApiError } from "@/lib/api";
import { ROLE_LABELS, type InvitationSendResult, type MemberItem } from "@/lib/member-types";

// 메일 서비스의 초당 요청 한도를 넘지 않도록 한 명씩 간격을 두고 보냅니다.
const SEND_INTERVAL_MS = 600;

type SendState = { kind: "waiting" } | { kind: "sending" } | { kind: "sent" } | { kind: "failed"; message: string };

type MemberBulkInvitationDialogProps = {
  members: MemberItem[];
  onError: (error: unknown) => string;
  /** 발송 중에는 대화상자를 닫지 못하게 합니다. */
  onBusyChange: (busy: boolean) => void;
  /** 발송이 끝나면 회원 목록의 상태를 새로 불러옵니다. */
  onFinished: () => void;
  onClose: () => void;
};

function stateText(state: SendState) {
  switch (state.kind) {
    case "waiting":
      return "대기";
    case "sending":
      return "보내는 중…";
    case "sent":
      return "발송 성공";
    case "failed":
      return `실패 · ${state.message}`;
  }
}

function stateClass(state: SendState) {
  if (state.kind === "sent") return "text-emerald-700 dark:text-emerald-300";
  if (state.kind === "failed") return "text-destructive";
  return "text-muted-foreground";
}

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** 선택한 회원에게 초대 메일을 한 명씩 보냅니다(회원별 발송 API 재사용). */
export function MemberBulkInvitationDialog({
  members,
  onError,
  onBusyChange,
  onFinished,
  onClose,
}: MemberBulkInvitationDialogProps) {
  const [phase, setPhase] = useState<"confirm" | "sending" | "done">("confirm");
  const [states, setStates] = useState<Record<string, SendState>>({});

  async function sendAll() {
    if (phase !== "confirm") return;
    setPhase("sending");
    onBusyChange(true);
    for (const [index, member] of members.entries()) {
      if (index > 0) await wait(SEND_INTERVAL_MS);
      setStates((prev) => ({ ...prev, [member.user_id]: { kind: "sending" } }));
      try {
        await api<InvitationSendResult>(`/admin/members/${member.user_id}/invitation`, {});
        setStates((prev) => ({ ...prev, [member.user_id]: { kind: "sent" } }));
      } catch (err) {
        const message = onError(err);
        setStates((prev) => ({
          ...prev,
          [member.user_id]: { kind: "failed", message: message || "로그인이 필요합니다." },
        }));
        // 로그인이 끊기면 나머지는 보내지 않습니다.
        if (err instanceof ApiError && err.status === 401) break;
      }
    }
    onBusyChange(false);
    setPhase("done");
    onFinished();
  }

  const sentCount = Object.values(states).filter((state) => state.kind === "sent").length;
  const failedCount = Object.values(states).filter((state) => state.kind === "failed").length;
  const skippedCount = members.length - sentCount - failedCount;

  return (
    <div className="grid min-w-0 gap-4">
      <DialogHeader>
        <DialogTitle>초대 메일 일괄 발송 · {members.length}명</DialogTitle>
        <DialogDescription>
          아래 회원에게 권한별 초대 메일을 한 명씩 보냅니다. 링크는 72시간 동안 한 번만 사용할 수 있고, 이전에 보낸
          링크는 무효가 됩니다.
        </DialogDescription>
      </DialogHeader>

      <div className="max-h-[50vh] overflow-y-auto rounded-md border">
        <table className="w-full text-sm">
          <thead className="sticky top-0 bg-muted text-left text-xs text-muted-foreground">
            <tr>
              <th scope="col" className="px-3 py-2 font-medium">본명</th>
              <th scope="col" className="px-3 py-2 font-medium">이메일</th>
              <th scope="col" className="px-3 py-2 font-medium">권한</th>
              <th scope="col" className="px-3 py-2 font-medium">결과</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {members.map((member) => {
              const state = states[member.user_id] ?? { kind: "waiting" };
              return (
                <tr key={member.user_id} data-testid="bulk-invitation-row">
                  <td className="px-3 py-2">{member.real_name ?? member.display_name}</td>
                  <td className="px-3 py-2 break-all">{member.email}</td>
                  <td className="px-3 py-2">{member.role ? ROLE_LABELS[member.role] : "-"}</td>
                  <td className={`px-3 py-2 ${stateClass(state)}`}>{phase === "confirm" ? "-" : stateText(state)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {phase === "done" && (
        <p role="status" className="text-sm font-medium">
          성공 {sentCount}명 · 실패 {failedCount}명{skippedCount > 0 ? ` · 미발송 ${skippedCount}명` : ""}
        </p>
      )}

      <DialogFooter className="items-center">
        {phase === "confirm" && (
          <>
            <span className="text-sm text-muted-foreground">총 {members.length}명에게 보낼까요?</span>
            <Button type="button" variant="outline" onClick={onClose}>
              취소
            </Button>
            <Button type="button" onClick={sendAll} disabled={members.length === 0}>
              {members.length}명에게 발송
            </Button>
          </>
        )}
        {phase === "sending" && <span className="text-sm text-muted-foreground">보내는 중입니다. 창을 닫지 마세요.</span>}
        {phase === "done" && (
          <Button type="button" onClick={onClose}>
            닫기
          </Button>
        )}
      </DialogFooter>
    </div>
  );
}
