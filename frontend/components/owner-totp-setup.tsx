"use client";

import { useEffect, useState, type FormEvent } from "react";
import Image from "next/image";
import Link from "next/link";
import { KeyRound } from "lucide-react";
import { OtpCodeField } from "@/components/otp-code-field";
import { PasswordInput } from "@/components/password-input";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { api, ApiError } from "@/lib/api";
import { OWNER_ADMIN_PATH } from "@/lib/home-path";
import type {
  OwnerAccessStatus,
  OwnerTotpCode,
  OwnerTotpResult,
  OwnerTotpSetup as SetupBody,
  OwnerTotpSetupResult,
} from "@/lib/owner-access-types";

type Step = "checking" | "start" | "scan" | "done";

/** Google OTP 최초 등록·재설정·분실 복구. 등록 자격과 번호 확인은 모두 백엔드가 합니다. */
export function OwnerTotpSetup() {
  const { unauthorized } = useAuthNavigation();
  const [step, setStep] = useState<Step>("checking");
  const [registered, setRegistered] = useState(false);
  // true: 지금 쓰는 OTP 대신 서버 설정 코드로 확인(최초 등록, 분실)
  const [usesSetupCode, setUsesSetupCode] = useState(true);
  const [code, setCode] = useState("");
  const [setupCode, setSetupCode] = useState("");
  // QR 코드와 키는 이 화면의 메모리에만 두고, 등록을 마치면 지웁니다.
  const [enrollment, setEnrollment] = useState<OwnerTotpSetupResult | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api<OwnerAccessStatus>("/auth/owner-access")
      .then((status) => {
        if (!active) return;
        setRegistered(status.totp_registered);
        setUsesSetupCode(!status.totp_registered);
        setStep("start");
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          unauthorized();
          return;
        }
        setError(err instanceof Error ? err.message : "OTP 상태를 확인하지 못했습니다.");
      });
    return () => {
      active = false;
    };
  }, [unauthorized]);

  async function run(action: () => Promise<void>) {
    if (pending) return;
    setPending(true);
    setError("");
    try {
      await action();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        unauthorized();
        return;
      }
      setError(err instanceof Error ? err.message : "요청을 처리하지 못했습니다.");
    } finally {
      setCode("");
      setPending(false);
    }
  }

  function handleStart(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void run(async () => {
      const body: SetupBody = usesSetupCode ? { setup_code: setupCode } : { code };
      setEnrollment(await api<OwnerTotpSetupResult>("/auth/owner-totp/setup", body));
      setSetupCode("");
      setStep("scan");
    });
  }

  function handleConfirm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void run(async () => {
      const body: OwnerTotpCode = { code };
      await api<OwnerTotpResult>("/auth/owner-totp/confirm", body);
      setEnrollment(null);
      setStep("done");
    });
  }

  function restart() {
    setEnrollment(null);
    setError("");
    setCode("");
    setStep("start");
  }

  const alert = error && (
    <p role="alert" className="text-sm text-destructive">
      {error}
    </p>
  );

  return (
    <main className="flex flex-1 items-center justify-center bg-muted p-6">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <KeyRound className="size-5" aria-hidden="true" />
            <h1>Google OTP {registered ? "재설정" : "등록"}</h1>
          </CardTitle>
          <CardDescription>최고관리자 페이지에 들어갈 때 쓰는 인증 앱을 연결합니다.</CardDescription>
        </CardHeader>
        <CardContent>
          {step === "checking" &&
            (alert || (
              <p role="status" className="text-sm text-muted-foreground">
                OTP 상태 확인 중…
              </p>
            ))}

          {step === "start" && (
            <form onSubmit={handleStart}>
              <FieldGroup>
                {usesSetupCode ? (
                  <Field>
                    <FieldLabel htmlFor="setup-code">서버 설정 코드</FieldLabel>
                    <PasswordInput
                      id="setup-code"
                      label="서버 설정 코드"
                      autoComplete="off"
                      maxLength={256}
                      value={setupCode}
                      onChange={(event) => setSetupCode(event.target.value)}
                      required
                    />
                    <FieldDescription>
                      Vercel 백엔드에 등록한 OWNER_TOTP_SETUP_CODE 값입니다. 계속하면 기존 OTP는 모두 해제됩니다.
                    </FieldDescription>
                  </Field>
                ) : (
                  <OtpCodeField id="current-otp" label="지금 쓰는 OTP 번호" value={code} onChange={setCode} />
                )}
                {alert}
                <Button type="submit" disabled={pending || (!usesSetupCode && code.length !== 6)}>
                  {pending ? "확인 중…" : "계속하기"}
                </Button>
                {registered && (
                  <Button
                    type="button"
                    variant="link"
                    size="sm"
                    onClick={() => {
                      setError("");
                      setUsesSetupCode(!usesSetupCode);
                    }}
                  >
                    {usesSetupCode ? "지금 쓰는 OTP로 확인" : "휴대폰을 잃어버려 OTP를 쓸 수 없어요"}
                  </Button>
                )}
              </FieldGroup>
            </form>
          )}

          {step === "scan" && enrollment && (
            <form onSubmit={handleConfirm}>
              <FieldGroup>
                <p className="text-sm">Google Authenticator에서 +를 누르고 QR 코드를 스캔하세요.</p>
                <Image
                  src={enrollment.qr_code}
                  alt="Google OTP 등록용 QR 코드"
                  width={208}
                  height={208}
                  unoptimized
                  className="mx-auto rounded-lg bg-white p-2"
                />
                <details className="text-sm">
                  <summary className="cursor-pointer text-muted-foreground">QR 코드를 스캔할 수 없나요?</summary>
                  <p className="mt-2">앱에서 설정 키 입력을 고르고 아래 키를 넣으세요. 다른 사람에게 보여 주지 마세요.</p>
                  <code className="mt-2 block rounded-md bg-muted p-2 font-mono text-xs break-all">
                    {enrollment.secret}
                  </code>
                </details>
                <OtpCodeField id="new-otp" label="앱에 표시된 6자리 번호" value={code} onChange={setCode} />
                {alert}
                <Button type="submit" disabled={pending || code.length !== 6}>
                  {pending ? "등록 중…" : "등록 완료"}
                </Button>
                <Button type="button" variant="link" size="sm" onClick={restart}>
                  처음부터 다시
                </Button>
              </FieldGroup>
            </form>
          )}

          {step === "done" && (
            <div className="grid gap-4">
              <p role="status" className="text-sm font-medium text-emerald-700 dark:text-emerald-300">
                Google OTP를 등록했습니다. 다른 기기의 로그인은 모두 해제했습니다.
              </p>
              <Button asChild>
                <Link href={OWNER_ADMIN_PATH}>최고관리자 페이지로 이동</Link>
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </main>
  );
}
