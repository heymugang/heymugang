"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api } from "@/lib/api";
import {
  INVITATION_STATUS_LABELS,
  ROLE_LABELS,
  type InvitationPreview,
  type InvitationSendResult,
  type MemberInvitation,
  type MemberItem,
} from "@/lib/member-types";

const DELIVERY_EVENT_LABELS: Record<string, string> = {
  sent: "메일 서버 접수",
  delivered: "받은편지함 전달",
  delivery_delayed: "전달 지연",
  bounced: "반송됨",
  complained: "스팸 신고",
  opened: "열람",
  clicked: "링크 클릭",
  failed: "전달 실패",
};

function formatTime(value: string | null) {
  if (!value) return "-";
  return new Date(value).toLocaleString("ko-KR", { dateStyle: "medium", timeStyle: "short" });
}

type MemberInvitationDialogProps = {
  member: MemberItem;
  onError: (error: unknown) => string;
  /** 발송 후 회원 목록의 상태를 새로 불러옵니다. */
  onSent: () => void;
};

/** 회원별 초대 메일: 미리보기(실제 디자인, 동작하지 않는 예시 링크) · 발송/재발송 · 발송 상태 확인 */
export function MemberInvitationDialog({ member, onError, onSent }: MemberInvitationDialogProps) {
  const [preview, setPreview] = useState<InvitationPreview | null>(null);
  const [invitation, setInvitation] = useState<MemberInvitation | null>(member.invitation);
  const [confirming, setConfirming] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const basePath = `/admin/members/${member.user_id}/invitation`;
  const status = invitation?.status ?? "not_sent";
  const canSend = member.login_allowed && member.must_change_password && status !== "used";
  const isResend = status !== "not_sent";

  useEffect(() => {
    let active = true;
    Promise.all([api<InvitationPreview>(`${basePath}/preview`), api<InvitationSendResult>(basePath)])
      .then(([mail, current]) => {
        if (!active) return;
        setPreview(mail);
        setInvitation(current.invitation);
      })
      .catch((err: unknown) => {
        if (active) setError(onError(err));
      });
    return () => {
      active = false;
    };
  }, [basePath, onError]);

  async function refreshStatus() {
    setError("");
    try {
      setInvitation((await api<InvitationSendResult>(basePath)).invitation);
    } catch (err) {
      setError(onError(err));
    }
  }

  async function sendInvitation() {
    if (pending) return;
    setPending(true);
    setError("");
    setNotice("");
    try {
      const result = await api<InvitationSendResult>(basePath, {});
      setInvitation(result.invitation);
      setNotice(isResend ? "초대 메일을 다시 보냈습니다. 이전 메일의 링크는 더 이상 쓸 수 없습니다." : "초대 메일을 보냈습니다.");
      setConfirming(false);
      onSent();
    } catch (err) {
      setError(onError(err));
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="grid min-w-0 gap-4">
      <DialogHeader>
        <DialogTitle>초대 메일 · {member.real_name ?? member.display_name}</DialogTitle>
        <DialogDescription>
          {member.email} · {member.role ? ROLE_LABELS[member.role] : "-"} 디자인 · 링크는 72시간 동안 한 번만 사용할 수 있습니다.
        </DialogDescription>
      </DialogHeader>

      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 rounded-md border px-4 py-3 text-sm sm:grid-cols-4">
        <dt className="text-muted-foreground">상태</dt>
        <dd className="font-medium">{INVITATION_STATUS_LABELS[status]}</dd>
        <dt className="text-muted-foreground">메일 전달</dt>
        <dd>{invitation?.delivery_event ? (DELIVERY_EVENT_LABELS[invitation.delivery_event] ?? invitation.delivery_event) : "-"}</dd>
        <dt className="text-muted-foreground">발송</dt>
        <dd>{formatTime(invitation?.sent_at ?? null)}</dd>
        <dt className="text-muted-foreground">{status === "used" ? "설정 완료" : "링크 만료"}</dt>
        <dd>{formatTime(status === "used" ? (invitation?.used_at ?? null) : (invitation?.expires_at ?? null))}</dd>
      </dl>

      <div className="min-w-0">
        <p className="mb-2 truncate text-sm">
          <span className="text-muted-foreground">제목</span> {preview?.subject ?? "불러오는 중…"}
        </p>
        {/* 백엔드가 만든 메일 HTML 을 스크립트 없이 보여 줍니다(sandbox: 스크립트·폼·팝업·상위 이동 차단). */}
        <iframe
          title="초대 메일 미리보기"
          sandbox="allow-same-origin"
          referrerPolicy="no-referrer"
          srcDoc={preview?.html ?? ""}
          className="h-[52vh] w-full rounded-md border bg-white"
        />
      </div>

      {notice && (
        <p role="status" className="text-sm font-medium text-emerald-700 dark:text-emerald-300">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {!canSend && (
        <p className="text-sm text-muted-foreground">
          {!member.login_allowed
            ? "로그인이 차단된 회원에게는 보낼 수 없습니다."
            : "이미 비밀번호를 설정한 회원입니다. 비밀번호를 잊었다면 임시 비밀번호 재설정을 이용해 주세요."}
        </p>
      )}

      <DialogFooter className="items-center">
        <Button type="button" variant="outline" onClick={refreshStatus} disabled={pending}>
          발송 상태 확인
        </Button>
        {confirming ? (
          <>
            <span className="text-sm text-muted-foreground">
              {member.email} 로 {isResend ? "다시 보낼까요? 이전 링크는 무효가 됩니다." : "보낼까요?"}
            </span>
            <Button type="button" variant="outline" onClick={() => setConfirming(false)} disabled={pending}>
              취소
            </Button>
            <Button type="button" onClick={sendInvitation} disabled={pending}>
              {pending ? "보내는 중…" : "확인"}
            </Button>
          </>
        ) : (
          <Button type="button" onClick={() => setConfirming(true)} disabled={!canSend || pending || !preview}>
            {isResend ? "재발송" : "초대 메일 발송"}
          </Button>
        )}
      </DialogFooter>
    </div>
  );
}
