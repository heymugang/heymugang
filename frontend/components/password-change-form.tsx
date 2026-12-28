"use client";

import { useState, type FormEvent } from "react";
import { OwnerAccessGate } from "@/components/owner-access-gate";
import { PasswordInput } from "@/components/password-input";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { api, ApiError } from "@/lib/api";
import { useAuthStore, type AuthUser } from "@/store/auth-store";

type PasswordChangeFormProps = {
  /** true: 임시 비밀번호로 처음 로그인한 회원. 바꾸기 전에는 백엔드도 회원 기능을 열지 않습니다. */
  forced?: boolean;
  /** true: 마이페이지 안의 카드로만 그립니다(화면 전체 배경 없이). */
  embedded?: boolean;
};

/** 비밀번호 변경: 최초 로그인(forced)과 마이페이지(/account)에서 함께 씁니다. */
export function PasswordChangeForm({ forced = false, embedded = false }: PasswordChangeFormProps) {
  const setUser = useAuthStore((state) => state.setUser);
  const isOwner = useAuthStore((state) => state.user?.role === "owner");
  const { unauthorized } = useAuthNavigation();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  // 변경 후 응답. 안내를 읽고 '계속하기'를 누르면 최초 로그인 화면을 끝냅니다.
  const [changedUser, setChangedUser] = useState<AuthUser | null>(null);
  const currentLabel = forced ? "임시 비밀번호" : "현재 비밀번호";

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    setChangedUser(null);
    if (newPassword !== confirmation) {
      setError("새 비밀번호와 새 비밀번호 확인이 서로 다릅니다.");
      return;
    }
    setPending(true);
    setError("");
    try {
      const user = await api<AuthUser>("/auth/password", {
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmation("");
      setChangedUser(user);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        unauthorized();
        return;
      }
      setError(err instanceof Error ? err.message : "비밀번호를 변경하지 못했습니다.");
    } finally {
      setPending(false);
    }
  }

  const card = (
      <Card className={embedded ? "w-full" : "w-full max-w-sm"}>
        <CardHeader>
          <CardTitle>
            {embedded ? (
              <h2>비밀번호 변경</h2>
            ) : (
              <h1>{forced ? "새 비밀번호 설정" : "비밀번호 변경"}</h1>
            )}
          </CardTitle>
          <CardDescription>
            {forced
              ? "임시 비밀번호로 로그인했습니다. 새 비밀번호로 바꾼 뒤 이용할 수 있어요."
              : "변경하면 다른 기기에서는 로그아웃됩니다."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {changedUser && (
            <p role="status" className="mb-4 text-sm font-medium text-emerald-700 dark:text-emerald-300">
              비밀번호가 변경되었습니다. 다음 로그인부터 새 비밀번호를 사용해 주세요.
            </p>
          )}
          {forced && changedUser ? (
            <Button type="button" className="w-full" onClick={() => setUser(changedUser)}>
              계속하기
            </Button>
          ) : (
            <form onSubmit={handleSubmit}>
              <FieldGroup>
                <Field>
                  <FieldLabel htmlFor="current-password">{currentLabel}</FieldLabel>
                  <PasswordInput
                    id="current-password"
                    label={currentLabel}
                    autoComplete="current-password"
                    maxLength={128}
                    value={currentPassword}
                    onChange={(event) => setCurrentPassword(event.target.value)}
                    required
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="new-password">새 비밀번호</FieldLabel>
                  <PasswordInput
                    id="new-password"
                    label="새 비밀번호"
                    autoComplete="new-password"
                    minLength={8}
                    maxLength={72}
                    value={newPassword}
                    onChange={(event) => setNewPassword(event.target.value)}
                    required
                  />
                  <FieldDescription>8자 이상 입력해 주세요.</FieldDescription>
                </Field>
                <Field>
                  <FieldLabel htmlFor="confirm-password">새 비밀번호 확인</FieldLabel>
                  <PasswordInput
                    id="confirm-password"
                    label="새 비밀번호 확인"
                    autoComplete="new-password"
                    maxLength={72}
                    value={confirmation}
                    onChange={(event) => setConfirmation(event.target.value)}
                    required
                  />
                </Field>
                {error && (
                  <p role="alert" className="text-sm text-destructive">
                    {error}
                  </p>
                )}
                <Button type="submit" disabled={pending}>
                  {pending ? "변경 중…" : "비밀번호 변경"}
                </Button>
              </FieldGroup>
            </form>
          )}
        </CardContent>
      </Card>
  );

  // OWNER 는 추가 인증을 마쳐야 비밀번호를 바꿀 수 있습니다(기능이 꺼져 있으면 바로 열립니다).
  const content = isOwner ? <OwnerAccessGate returnTo="account">{card}</OwnerAccessGate> : card;

  if (embedded) return content;
  return <main className="flex flex-1 items-center justify-center bg-muted p-6">{content}</main>;
}
