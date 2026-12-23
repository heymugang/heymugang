"use client";

import { useEffect } from "react";
import { resumePresence, sendHeartbeat } from "@/lib/office-presence";

// 백엔드 HEARTBEAT_SECONDS(30)와 같습니다. 만료(TTL 120초) 전에 여러 번 보내 일시적 실패를 견딥니다.
const HEARTBEAT_MS = 30_000;

/**
 * OWNER·ADMIN 이 사이트를 열어 둔 동안 HEYMUGANG OFFICE 자리에 앉아 있음을 알립니다.
 * 브라우저를 닫거나 연결이 끊기면 heartbeat 가 멈추고, 백엔드가 TTL 이 지난 연결을 공석으로 처리합니다.
 */
export function useOfficeHeartbeat(enabled: boolean) {
  useEffect(() => {
    if (!enabled) return;
    resumePresence();
    const beat = () => {
      sendHeartbeat().catch(() => {});
    };
    const onVisible = () => {
      if (document.visibilityState === "visible") beat();
    };
    beat();
    const timer = window.setInterval(beat, HEARTBEAT_MS);
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("online", beat);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("online", beat);
    };
  }, [enabled]);
}
