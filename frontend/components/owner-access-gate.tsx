"use client";

import { useEffect, useState, type ReactNode } from "react";
import { ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { api, ApiError } from "@/lib/api";
import type {
  OwnerAccessReturn,
  OwnerAccessStart,
  OwnerAccessStartResult,
  OwnerAccessStatus,
} from "@/lib/owner-access-types";

type GateState = "checking" | "locked" | "open" | "error";

type OwnerAccessGateProps = {
  /** 인증 뒤 돌아올 화면 */
  returnTo: OwnerAccessReturn;
  children: ReactNode;
};

/**
 * OWNER 전용 추가 인증(Cloudflare Access) 안내. 기능이 꺼져 있으면 children 을 그대로 보여 줍니다.
 * 화면 안내용이며, 실제 차단은 백엔드 require_owner 가 요청마다 합니다.
 */
export function OwnerAccessGate({ returnTo, children }: OwnerAccessGateProps) {
  const { unauthorized } = useAuthNavigation();
  const [state, setState] = useState<GateState>("checking");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    let timer: number | undefined;

    async function loadStatus() {
      try {
        const status = await api<OwnerAccessStatus>("/auth/owner-access");
        if (!active) return;
        if (!status.required) {
          setState("open");
        } else if (status.expires_in > 0) {
          setState("open");
          // 인증 시간이 끝나면 다시 인증 화면으로 바꿉니다.
          timer = window.setTimeout(() => setState("locked"), status.expires_in * 1000);
        } else {
          setState("locked");
        }
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          unauthorized();
          return;
        }
        setError(err instanceof Error ? err.message : "추가 인증 상태를 확인하지 못했습니다.");
        setState("error");
      }
    }

    void loadStatus();
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [reloadKey, unauthorized]);

  async function startVerification() {
    if (pending) return;
    setPending(true);
    setError("");
    try {
      const body: OwnerAccessStart = { return_to: returnTo };
      const { authorization_url } = await api<OwnerAccessStartResult>("/auth/owner-access/start", body);
      window.location.assign(authorization_url);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        unauthorized();
        return;
      }
      setError(err instanceof Error ? err.message : "추가 인증을 시작하지 못했습니다.");
      setPending(false);
    }
  }

  function retry() {
    setError("");
    setState("checking");
    setReloadKey((key) => key + 1);
  }

  if (state === "open") return children;

  return (
    <div className="flex flex-1 items-center justify-center bg-background p-6">
      {state === "checking" ? (
        <p role="status" className="text-sm text-muted-foreground">
          추가 인증 상태 확인 중…
        </p>
      ) : (
        <Card className="w-full max-w-sm">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="size-5" aria-hidden="true" />
              <h2>최고관리자 추가 인증</h2>
            </CardTitle>
            <CardDescription>
              Cloudflare에서 이메일로 받은 일회용 인증번호를 입력해 주세요. 인증은 1시간 동안 유지됩니다.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4">
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            {state === "error" ? (
              <Button type="button" variant="outline" onClick={retry}>
                다시 확인
              </Button>
            ) : (
              <Button type="button" onClick={() => void startVerification()} disabled={pending}>
                {pending ? "이동 중…" : "Cloudflare 인증"}
              </Button>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
