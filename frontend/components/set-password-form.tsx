"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { PasswordInput } from "@/components/password-input";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { api } from "@/lib/api";
import type {
  InvitationComplete,
  InvitationCompleteResult,
  InvitationInfo,
  InvitationTokenRequest,
} from "@/lib/member-types";
import { useAuthStore } from "@/store/auth-store";

const INVALID_LINK_MESSAGE = "링크가 만료되었거나 이미 사용되었습니다. 최고관리자에게 새 초대 메일을 요청해 주세요.";

type PageState =
  | { kind: "checking" }
  | { kind: "invalid"; message: string }
  | { kind: "ready"; token: string; info: InvitationInfo }
  | { kind: "done" };

function readToken() {
  return new URLSearchParams(window.location.hash.slice(1)).get("token") ?? "";
}

/**
 * 초대 메일의 '내 비밀번호 설정하기' 링크(/set-password#token=…).
 * - 토큰은 주소의 # 뒤에만 있어 서버·접속 기록·Referer 로 전달되지 않고, 읽은 뒤 주소창에서 지웁니다(저장하지 않음).
 * - 페이지를 여는 것만으로는 링크가 소모되지 않습니다(메일 보안 스캐너 대비). 비밀번호를 제출할 때만 사용 처리됩니다.
 */
export function SetPasswordForm() {
  const user = useAuthStore((state) => state.user);
  const setUser = useAuthStore((state) => state.setUser);
  const [state, setState] = useState<PageState>({ kind: "checking" });
  const [newPassword, setNewPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const token = readToken();
    const removeTokenFromAddress = () => {
      if (window.location.hash) window.history.replaceState(null, "", window.location.pathname);
    };
    const check = token
      ? api<InvitationInfo>("/member-invitations/verify", { token } satisfies InvitationTokenRequest)
      : Promise.reject(new Error(INVALID_LINK_MESSAGE));
    check
      .then((info) => {
        if (active) setState({ kind: "ready", token, info });
      })
      .catch((err: unknown) => {
        if (active) setState({ kind: "invalid", message: err instanceof Error ? err.message : INVALID_LINK_MESSAGE });
      })
      .finally(removeTokenFromAddress);
    return () => {
      active = false;
    };
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || state.kind !== "ready") return;
    if (newPassword !== confirmation) {
      setError("새 비밀번호와 비밀번호 확인이 서로 다릅니다.");
      return;
    }
    setPending(true);
    setError("");
    try {
      const body: InvitationComplete = {
        token: state.token,
        new_password: newPassword,
        password_confirmation: confirmation,
      };
      await api<InvitationCompleteResult>("/member-invitations/complete", body);
      setNewPassword("");
      setConfirmation("");
      // 이 브라우저에 다른 계정(또는 게스트)으로 로그인되어 있었다면 로그아웃해서 새 비밀번호로 다시 로그인하게 합니다.
      if (user) {
        await api("/logout", {}).catch(() => {});
        setUser(null);
      }
      setState({ kind: "done" });
    } catch (err) {
      setError(err instanceof Error ? err.message : "비밀번호를 설정하지 못했습니다.");
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="flex flex-1 items-center justify-center bg-muted p-6">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>
            <h1>내 비밀번호 설정</h1>
          </CardTitle>
          <CardDescription>
            {state.kind === "ready"
              ? `${state.info.display_name} 계정(${state.info.email})의 비밀번호를 정해 주세요.`
              : "헤이무강 초대 메일의 링크로 처음 사용할 비밀번호를 정합니다."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {state.kind === "checking" && (
            <p role="status" className="text-sm text-muted-foreground">
              링크를 확인하고 있어요…
            </p>
          )}

          {state.kind === "invalid" && (
            <div className="grid gap-4">
              <p role="alert" className="text-sm text-destructive">
                {state.message}
              </p>
              <Button asChild variant="outline">
                <Link href="/">메인으로 이동</Link>
              </Button>
            </div>
          )}

          {state.kind === "done" && (
            <div className="grid gap-4">
              <p role="status" className="text-sm font-medium text-emerald-700 dark:text-emerald-300">
                비밀번호를 설정했어요. 새 비밀번호로 로그인해 주세요. 이 링크는 더 이상 사용할 수 없어요.
              </p>
              <Button asChild>
                <Link href="/login">로그인하러 가기</Link>
              </Button>
            </div>
          )}

          {state.kind === "ready" && (
            <form onSubmit={handleSubmit}>
              {/* 비밀번호 관리자가 어느 계정의 비밀번호인지 알 수 있게 이메일을 함께 둡니다(화면에는 보이지 않음). */}
              <input type="email" name="username" autoComplete="username" value={state.info.email} readOnly hidden />
              <FieldGroup>
                {user && user.email !== state.info.email && (
                  <p className="text-sm text-amber-700 dark:text-amber-300">
                    지금 이 브라우저는 다른 계정으로 로그인되어 있어요. 설정을 마치면 로그아웃됩니다.
                  </p>
                )}
                <Field>
                  <FieldLabel htmlFor="invite-new-password">새 비밀번호</FieldLabel>
                  <PasswordInput
                    id="invite-new-password"
                    label="새 비밀번호"
                    autoComplete="new-password"
                    minLength={8}
                    maxLength={72}
                    value={newPassword}
                    onChange={(event) => setNewPassword(event.target.value)}
                    required
                  />
                  <FieldDescription>8자 이상 입력해 주세요. 다른 사이트와 같은 비밀번호는 피해 주세요.</FieldDescription>
                </Field>
                <Field>
                  <FieldLabel htmlFor="invite-confirm-password">비밀번호 확인</FieldLabel>
                  <PasswordInput
                    id="invite-confirm-password"
                    label="비밀번호 확인"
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
                  {pending ? "설정 중…" : "비밀번호 설정"}
                </Button>
              </FieldGroup>
            </form>
          )}
        </CardContent>
      </Card>
    </main>
  );
}
