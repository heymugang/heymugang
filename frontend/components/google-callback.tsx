"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { api } from "@/lib/api";
import type { AuthUser } from "@/store/auth-store";

async function finishGoogleLogin(): Promise<AuthUser> {
  const params = new URLSearchParams(window.location.search);
  // 한 번만 쓰는 인증 코드는 읽은 뒤 주소창에서 지웁니다.
  window.history.replaceState(null, "", window.location.pathname);
  if (params.get("error") === "access_denied") throw new Error("Google 로그인이 취소되었습니다.");
  const code = params.get("code");
  const state = params.get("state");
  if (!code || !state) throw new Error("Google 로그인 정보가 없습니다. 다시 로그인해 주세요.");
  return api<AuthUser>("/auth/google/callback", { code, state });
}

/** 멤버십 Google 로그인 마무리: 토큰은 백엔드가 HttpOnly 쿠키로만 다루고 이 화면에는 회원 표시 정보만 옵니다. */
export function GoogleCallback() {
  const { loginSuccess } = useAuthNavigation();
  const [error, setError] = useState("");
  const startedRef = useRef(false);

  useEffect(() => {
    // 인증 코드는 한 번만 쓸 수 있어 effect 가 다시 실행돼도 한 번만 보냅니다.
    if (startedRef.current) return;
    startedRef.current = true;
    finishGoogleLogin()
      .then(loginSuccess)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Google 로그인에 실패했습니다."));
  }, [loginSuccess]);

  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-4 bg-muted p-6 text-center">
      {error ? (
        <>
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
          <Button asChild>
            <Link href="/login">로그인으로 돌아가기</Link>
          </Button>
        </>
      ) : (
        <p role="status" className="text-sm text-muted-foreground">
          Google 로그인을 확인하는 중…
        </p>
      )}
    </main>
  );
}
