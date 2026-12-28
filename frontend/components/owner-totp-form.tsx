"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { OtpCodeField } from "@/components/otp-code-field";
import { Button } from "@/components/ui/button";
import { FieldGroup } from "@/components/ui/field";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { api, ApiError } from "@/lib/api";
import { OWNER_OTP_PATH } from "@/lib/home-path";
import type { OwnerAccessStatus, OwnerTotpCode } from "@/lib/owner-access-types";

/** 최고관리자 페이지에 들어가기 전 Google OTP 6자리 입력 */
export function OwnerTotpForm({ onVerified }: { onVerified: (status: OwnerAccessStatus) => void }) {
  const { unauthorized } = useAuthNavigation();
  const [code, setCode] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    setPending(true);
    setError("");
    try {
      const body: OwnerTotpCode = { code };
      onVerified(await api<OwnerAccessStatus>("/auth/owner-totp/verify", body));
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        unauthorized();
        return;
      }
      setCode("");
      setError(err instanceof Error ? err.message : "인증번호를 확인하지 못했습니다.");
      setPending(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <FieldGroup>
        <OtpCodeField id="owner-otp" label="인증번호 6자리" value={code} onChange={setCode} />
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <Button type="submit" disabled={pending || code.length !== 6}>
          {pending ? "확인 중…" : "확인"}
        </Button>
        <Button asChild variant="link" size="sm">
          <Link href={OWNER_OTP_PATH}>휴대폰을 바꾸거나 잃어버렸나요?</Link>
        </Button>
      </FieldGroup>
    </form>
  );
}
