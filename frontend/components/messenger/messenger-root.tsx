"use client";

import { useEffect } from "react";
import { MessageCircle } from "lucide-react";
import { MessengerWindow } from "@/components/messenger/messenger-window";
import { MessengerEngine } from "@/lib/messenger-engine";
import { formatBadge } from "@/lib/messenger-format";
import { useMessengerStore } from "@/store/messenger-store";

/**
 * HEYMUGANG TEAM 메신저(OWNER·ADMIN 전용). AppShell 에 한 번만 붙습니다.
 * 창을 닫아도 동기화 엔진은 계속 돌아 새 메시지 수가 버튼에 표시되고, 화면을 떠나면(로그아웃·권한 해제) 캐시를 모두 지웁니다.
 */
export function MessengerRoot() {
  const open = useMessengerStore((state) => state.open);
  const unreadTotal = useMessengerStore((state) => state.unreadTotal);

  useEffect(() => {
    const engine = new MessengerEngine();
    engine.start();
    return () => {
      engine.stop();
      useMessengerStore.getState().reset();
    };
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || event.defaultPrevented || event.isComposing) return;
      if (event.target instanceof Element && event.target.closest('[role="dialog"],[role="menu"]')) return;
      close(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <>
      {open && <MessengerWindow onClose={close} />}
      <button
        type="button"
        onClick={() => useMessengerStore.getState().setOpen(!open)}
        aria-label={`팀 메신저 ${open ? "닫기" : "열기"}${unreadTotal ? ` (읽지 않은 메시지 ${unreadTotal}개)` : ""}`}
        aria-expanded={open}
        className={`fixed right-5 bottom-5 z-40 inline-flex size-14 items-center justify-center rounded-full bg-[#DBC5FA] text-violet-950 shadow-[0_10px_30px_-8px_rgba(124,58,237,0.6)] transition-transform outline-none hover:scale-105 focus-visible:ring-4 focus-visible:ring-violet-300 ${
          open ? "max-sm:hidden" : ""
        }`}
      >
        <MessageCircle aria-hidden="true" className="size-6" />
        {unreadTotal > 0 && (
          <span className="absolute -top-1 -right-1 min-w-5 rounded-full bg-rose-500 px-1.5 text-center text-[11px] leading-5 font-bold text-white ring-2 ring-background">
            {formatBadge(unreadTotal)}
          </span>
        )}
      </button>
    </>
  );
}

/** 최소화: 보던 방 그대로 숨김 · 닫기: 숨기고 다음에 열 때 목록부터 */
function close(resetView: boolean) {
  const state = useMessengerStore.getState();
  state.setOpen(false);
  if (resetView) state.showList();
}
