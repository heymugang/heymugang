"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { OWNER_ADMIN_PATH } from "@/lib/home-path";
import type { OwnerAccessCallback as CallbackBody, OwnerAccessResult } from "@/lib/owner-access-types";

async function finishOwnerAccess(): Promise<OwnerAccessResult> {
  const params = new URLSearchParams(window.location.search);
  // 한 번만 쓰는 인증 코드는 읽은 뒤 주소창에서 지웁니다.
  window.history.replaceState(null, "", window.location.pathname);
  const code = params.get("code");
  const state = params.get("state");
  if (!code || !state) throw new Error("추가 인증이 취소되었거나 완료되지 않았습니다. 다시 인증해 주세요.");
  const body: CallbackBody = { code, state };
  return api<OwnerAccessResult>("/auth/owner-access/callback", body);
}

/** Cloudflare 추가 인증 마무리: 검증과 쿠키 발급은 백엔드가 하고, 이 화면은 돌아갈 화면으로만 옮깁니다. */
export function OwnerAccessCallback() {
  const router = useRouter();
  const [error, setError] = useState("");
  const startedRef = useRef(false);

  useEffect(() => {
    // 인증 코드는 한 번만 쓸 수 있어 effect 가 다시 실행돼도 한 번만 보냅니다.
    if (startedRef.current) return;
    startedRef.current = true;
    finishOwnerAccess()
      .then(({ return_path }) => router.replace(return_path))
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "추가 인증에 실패했습니다."));
  }, [router]);

  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-4 bg-muted p-6 text-center">
      {error ? (
        <>
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
          <Button asChild>
            <Link href={OWNER_ADMIN_PATH}>최고관리자 페이지로 돌아가기</Link>
          </Button>
        </>
      ) : (
        <p role="status" className="text-sm text-muted-foreground">
          추가 인증을 확인하는 중…
        </p>
      )}
    </main>
  );
}
