"use client";

import { useEffect, useState } from "react";
import { OfficeIllustration, type SeatOnline } from "@/components/office-illustration";
import { api } from "@/lib/api";
import { openDirectByCharacter } from "@/lib/messenger-actions";
import { onSeated, type OfficePresence } from "@/lib/office-presence";
import { pixelFont } from "@/lib/pixel-font";
import { useAuthStore } from "@/store/auth-store";

// 백엔드가 poll_seconds 를 주기 전 첫 간격(초). 백엔드 POLL_SECONDS 와 같습니다.
const DEFAULT_POLL_SECONDS = 15;

/** 자리 상태를 주기적으로 다시 받아 옵니다. 화면을 보고 있는 모든 관리자에게 같은 간격으로 반영됩니다. */
function useOfficePresence(): SeatOnline {
  const [online, setOnline] = useState<SeatOnline>({});

  useEffect(() => {
    let active = true;
    let timer: number | undefined;
    // 화면 복귀로 load 가 겹치면 마지막 요청만 반영하고 타이머도 하나만 둡니다.
    let latest = 0;

    async function load() {
      window.clearTimeout(timer);
      const request = ++latest;
      let pollSeconds = DEFAULT_POLL_SECONDS;
      try {
        const presence = await api<OfficePresence>("/office/presence");
        pollSeconds = presence.poll_seconds;
        if (active && request === latest) {
          setOnline(
            presence.available
              ? Object.fromEntries(presence.seats.map((seat) => [seat.character_key, seat.online]))
              : {},
          );
        }
      } catch {
        // 확인하지 못하면 원래 그림을 보여 줍니다(추측으로 공석·근무 중을 표시하지 않음).
        if (active && request === latest) setOnline({});
      }
      if (active && request === latest) timer = window.setTimeout(load, pollSeconds * 1000);
    }

    function onVisible() {
      if (document.visibilityState === "visible") void load();
    }

    void load();
    document.addEventListener("visibilitychange", onVisible);
    // 내 첫 heartbeat 가 이 화면의 첫 조회보다 늦게 끝나도 내 자리가 바로 '근무 중'으로 보이게 합니다.
    const unsubscribe = onSeated(() => void load());
    return () => {
      active = false;
      unsubscribe();
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, []);

  return online;
}

/** 팀 페이지의 HEYMUGANG OFFICE: 동물 캐릭터 4마리와 황동 명패, 실시간 자리 상태 */
export function TeamOffice() {
  const online = useOfficePresence();
  // OWNER·ADMIN 은 캐릭터·명패를 눌러 팀 메신저 1:1 대화를 엽니다.
  const isStaff = useAuthStore((state) => Boolean(state.user?.is_admin && !state.user.must_change_password));
  return (
    <section aria-labelledby="team-office-title" className="w-full">
      <div className="mb-4 flex items-center gap-3">
        <span aria-hidden="true" className="h-6 w-1.5 bg-violet-500" />
        <h2
          id="team-office-title"
          className={`${pixelFont.className} text-sm tracking-tight text-violet-700 sm:text-base dark:text-violet-200`}
        >
          HEYMUGANG OFFICE
        </h2>
        <span aria-hidden="true" className="h-px flex-1 bg-violet-500/30" />
      </div>
      <OfficeIllustration online={online} onOpenChat={isStaff ? (character) => void openDirectByCharacter(character) : undefined} />
    </section>
  );
}
