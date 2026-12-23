"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { CharacterSprite } from "@/components/pixel-sprite";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { MemberInvitationDialog } from "@/components/member-invitation-dialog";
import { api, ApiError } from "@/lib/api";
import {
  INVITATION_STATUS_LABELS,
  ROLE_LABELS,
  type AssignableRole,
  type MemberActionResult,
  type MemberCreate,
  type MemberItem,
  type MemberList,
  type MemberLoginAccessUpdate,
  type MemberPasswordReset,
  type MemberRegister,
  type MemberRoleUpdate,
} from "@/lib/member-types";

// 모든 변경은 대상과 내용을 확인하는 대화상자를 거칩니다.
// 초대 메일(invitation)은 미리보기·발송·상태 확인을 한 대화상자에서 처리합니다.
type MemberAction =
  | { kind: "invitation"; member: MemberItem }
  | { kind: "create" }
  | { kind: "register"; member: MemberItem }
  | { kind: "role"; member: MemberItem; role: AssignableRole }
  | { kind: "login_access"; member: MemberItem; login_allowed: boolean }
  | { kind: "password"; member: MemberItem };

type MemberFormAction = Exclude<MemberAction, { kind: "invitation" }>;

type MemberRequest =
  | MemberCreate
  | MemberRegister
  | MemberRoleUpdate
  | MemberLoginAccessUpdate
  | MemberPasswordReset;

const BASE_PATH = "/admin/members";
const controlClass = "h-9 rounded-md border border-input bg-background px-2 text-sm";

function memberStatus(member: MemberItem) {
  if (!member.role) return "미등록(로그인 불가)";
  if (!member.login_allowed) return "로그인 차단";
  return member.must_change_password ? "임시 비밀번호" : "사용 중";
}

function invitationText(member: MemberItem) {
  if (!member.role || member.role === "owner") return "-";
  if (!member.invitation) return "확인 불가";
  return INVITATION_STATUS_LABELS[member.invitation.status];
}

function actionText(action: MemberFormAction): { title: string; description: string; submit: string } {
  switch (action.kind) {
    case "create":
      return {
        title: "회원 계정 생성",
        description: "안내 메일은 발송되지 않습니다. 임시 비밀번호는 본인에게 직접 전달해 주세요.",
        submit: "생성",
      };
    case "register":
      return {
        title: "기존 계정 등록",
        description: `${action.member.email} 계정을 회원으로 등록합니다. 비밀번호는 바뀌지 않습니다.`,
        submit: "등록",
      };
    case "role":
      return {
        title: "권한 변경",
        description: `${action.member.real_name} (${action.member.email}) 님의 권한을 ${ROLE_LABELS[action.role]}(으)로 바꿉니다.`,
        submit: "변경",
      };
    case "login_access":
      return {
        title: action.login_allowed ? "로그인 허용" : "로그인 차단",
        description: `${action.member.real_name} (${action.member.email}) 님의 로그인을 ${action.login_allowed ? "허용합니다" : "차단합니다. 이미 로그인한 상태여도 바로 막힙니다"}.`,
        submit: action.login_allowed ? "허용" : "차단",
      };
    case "password":
      return {
        title: "임시 비밀번호 재설정",
        description: `${action.member.real_name} (${action.member.email}) 님의 비밀번호를 임시 비밀번호로 바꿉니다. 다음 이용 전에 본인이 새 비밀번호를 정해야 합니다.`,
        submit: "재설정",
      };
  }
}

function buildRequest(action: MemberFormAction, form: FormData): { path: string; body: MemberRequest } {
  const text = (name: string) => String(form.get(name) ?? "");
  const profile = (): MemberRegister => ({
    real_name: text("real_name").trim(),
    role: text("role") === "admin" ? "admin" : "user",
    team_name: text("team_name").trim() || null,
  });
  switch (action.kind) {
    case "create":
      return { path: BASE_PATH, body: { ...profile(), email: text("email").trim(), password: text("password") } };
    case "register":
      return { path: `${BASE_PATH}/${action.member.user_id}/register`, body: profile() };
    case "role":
      return { path: `${BASE_PATH}/${action.member.user_id}/role`, body: { role: action.role } };
    case "login_access":
      return {
        path: `${BASE_PATH}/${action.member.user_id}/login-access`,
        body: { login_allowed: action.login_allowed },
      };
    case "password":
      return { path: `${BASE_PATH}/${action.member.user_id}/password`, body: { password: text("password") } };
  }
}

/** 회원 관리(최고관리자 전용). 본명은 이 화면에서만 표시합니다. */
export function MemberManagement({ onUnauthorized }: { onUnauthorized: () => void }) {
  const [members, setMembers] = useState<MemberItem[] | null>(null);
  const [error, setError] = useState("");
  // 닫히는 동안에도 내용이 보이도록 action 은 남겨 두고 열림 여부만 바꿉니다.
  const [action, setAction] = useState<MemberAction | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);

  function openAction(next: MemberAction) {
    setAction(next);
    setDialogOpen(true);
  }

  const handleError = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) {
        onUnauthorized();
        return "";
      }
      return err instanceof Error ? err.message : "회원 정보를 처리하지 못했습니다.";
    },
    [onUnauthorized],
  );

  const loadMembers = useCallback(async () => {
    try {
      const data = await api<MemberList>(BASE_PATH);
      setMembers(data.items);
      setError("");
    } catch (err) {
      setError(handleError(err));
    }
  }, [handleError]);

  useEffect(() => {
    let active = true;
    api<MemberList>(BASE_PATH)
      .then((data) => {
        if (active) setMembers(data.items);
      })
      .catch((err: unknown) => {
        if (active) setError(handleError(err));
      });
    return () => {
      active = false;
    };
  }, [handleError]);

  return (
    <div className="max-w-5xl">
      <h2 className="text-2xl font-semibold tracking-tight">회원 관리</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        지정된 회원만 로그인할 수 있습니다. 본명은 이 화면에서만 표시됩니다.
      </p>
      <Button type="button" variant="outline" className="mt-4" onClick={() => openAction({ kind: "create" })}>
        회원 계정 생성
      </Button>

      {error && (
        <p role="alert" className="mt-4 text-sm text-destructive">
          {error}
        </p>
      )}

      <div className="mt-4 overflow-x-auto border border-foreground/70">
        <table className="w-full min-w-[820px] text-sm">
          <thead className="bg-muted/60 text-left text-xs text-muted-foreground">
            <tr>
              {["표시 이름", "본명", "이메일", "권한", "상태", "초대 메일", "관리"].map((label) => (
                <th key={label} scope="col" className="px-4 py-2.5 font-medium">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y">
            {members?.map((member) => (
              <tr key={member.user_id}>
                <td className="px-4 py-2.5">
                  <span className="flex items-center gap-2">
                    {member.character_key && <CharacterSprite character={member.character_key} className="size-7" />}
                    {member.display_name}
                  </span>
                </td>
                <td className="px-4 py-2.5">
                  {member.real_name ?? "-"}
                  {member.team_name && <span className="ml-1 text-xs text-muted-foreground">({member.team_name})</span>}
                </td>
                <td className="px-4 py-2.5">{member.email}</td>
                <td className="px-4 py-2.5">{member.role ? ROLE_LABELS[member.role] : "-"}</td>
                <td className="px-4 py-2.5">{memberStatus(member)}</td>
                <td className="px-4 py-2.5">{invitationText(member)}</td>
                <td className="px-4 py-2.5">
                  <MemberActions member={member} onSelect={openAction} />
                </td>
              </tr>
            ))}
            {!members?.length && (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-muted-foreground">
                  {members ? "회원이 없습니다." : error ? "-" : "불러오는 중…"}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className={action?.kind === "invitation" ? "sm:max-w-3xl" : undefined}>
          {action?.kind === "invitation" ? (
            <MemberInvitationDialog
              key={action.member.user_id}
              member={action.member}
              onError={handleError}
              onSent={() => void loadMembers()}
            />
          ) : action && (
            <MemberActionForm
              action={action}
              onError={handleError}
              onDone={() => {
                setDialogOpen(false);
                void loadMembers();
              }}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function MemberActions({ member, onSelect }: { member: MemberItem; onSelect: (action: MemberAction) => void }) {
  if (member.role === "owner") return <span className="text-xs text-muted-foreground">보호된 계정</span>;
  if (!member.role) {
    return (
      <Button type="button" size="sm" variant="outline" onClick={() => onSelect({ kind: "register", member })}>
        회원 등록
      </Button>
    );
  }
  const nextRole: AssignableRole = member.role === "admin" ? "user" : "admin";
  return (
    <span className="flex flex-wrap gap-2">
      <Button type="button" size="sm" variant="outline" onClick={() => onSelect({ kind: "role", member, role: nextRole })}>
        {nextRole === "admin" ? "ADMIN 부여" : "ADMIN 회수"}
      </Button>
      <Button
        type="button"
        size="sm"
        variant="outline"
        onClick={() => onSelect({ kind: "login_access", member, login_allowed: !member.login_allowed })}
      >
        {member.login_allowed ? "로그인 차단" : "로그인 허용"}
      </Button>
      <Button type="button" size="sm" variant="outline" onClick={() => onSelect({ kind: "password", member })}>
        비밀번호 재설정
      </Button>
      <Button type="button" size="sm" variant="outline" onClick={() => onSelect({ kind: "invitation", member })}>
        초대 메일
      </Button>
    </span>
  );
}

type MemberActionFormProps = {
  action: MemberFormAction;
  onError: (error: unknown) => string;
  onDone: () => void;
};

function MemberActionForm({ action, onError, onDone }: MemberActionFormProps) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const text = actionText(action);
  const needsProfile = action.kind === "create" || action.kind === "register";
  const needsPassword = action.kind === "create" || action.kind === "password";

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const { path, body } = buildRequest(action, new FormData(event.currentTarget));
    setPending(true);
    setError("");
    try {
      await api<MemberActionResult>(path, body);
      onDone();
    } catch (err) {
      setError(onError(err));
      setPending(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="grid gap-4">
      <DialogHeader>
        <DialogTitle>{text.title}</DialogTitle>
        <DialogDescription>{text.description}</DialogDescription>
      </DialogHeader>
      <FieldGroup>
        {action.kind === "create" && (
          <Field>
            <FieldLabel htmlFor="member-email">이메일</FieldLabel>
            <Input id="member-email" name="email" type="email" autoComplete="off" maxLength={254} required />
          </Field>
        )}
        {needsProfile && (
          <>
            <Field>
              <FieldLabel htmlFor="member-real-name">본명</FieldLabel>
              <Input id="member-real-name" name="real_name" autoComplete="off" maxLength={50} required />
            </Field>
            <Field>
              <FieldLabel htmlFor="member-role">권한</FieldLabel>
              <select id="member-role" name="role" defaultValue="user" className={controlClass}>
                <option value="user">USER</option>
                <option value="admin">ADMIN</option>
              </select>
            </Field>
            <Field>
              <FieldLabel htmlFor="member-team">팀(선택)</FieldLabel>
              <Input id="member-team" name="team_name" autoComplete="off" maxLength={50} />
            </Field>
          </>
        )}
        {needsPassword && (
          <Field>
            <FieldLabel htmlFor="member-password">임시 비밀번호</FieldLabel>
            <Input
              id="member-password"
              name="password"
              type="password"
              autoComplete="new-password"
              minLength={8}
              maxLength={72}
              required
            />
            <FieldDescription>8자 이상. 본인이 처음 로그인할 때 새 비밀번호로 바꿉니다.</FieldDescription>
          </Field>
        )}
      </FieldGroup>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <DialogFooter>
        <Button type="submit" disabled={pending}>
          {pending ? "처리 중…" : text.submit}
        </Button>
      </DialogFooter>
    </form>
  );
}
