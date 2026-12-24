"use client";

import { useEffect, useRef, useState } from "react";
import {
  Bell,
  BellOff,
  ChevronLeft,
  LogOut,
  Maximize2,
  Minimize2,
  Minus,
  MoreVertical,
  Pencil,
  Pin,
  PinOff,
  Plus,
  UserPlus,
  X,
} from "lucide-react";
import { GroupAvatar, MemberAvatar } from "@/components/messenger/member-avatar";
import { RoomDialogs, type RoomDialog } from "@/components/messenger/room-dialogs";
import { RoomList } from "@/components/messenger/room-list";
import { RoomView } from "@/components/messenger/room-view";
import { leaveRoom, updateSettings } from "@/lib/messenger-actions";
import { pixelFont } from "@/lib/pixel-font";
import { useMessengerStore } from "@/store/messenger-store";

const NOTICE_MS = 3500;
const iconButton =
  "inline-flex size-8 items-center justify-center rounded-full text-violet-900/80 outline-none hover:bg-white/50 focus-visible:ring-2 focus-visible:ring-violet-500 dark:text-violet-100 dark:hover:bg-white/10";

/** 메신저 창: 오른쪽 아래 작은 창(PC) · 전체 화면(모바일 또는 전체 화면 버튼) */
export function MessengerWindow({ onClose }: { onClose: (resetView: boolean) => void }) {
  const view = useMessengerStore((state) => state.view);
  const activeRoomId = useMessengerStore((state) => state.activeRoomId);
  const fullscreen = useMessengerStore((state) => state.fullscreen);
  const status = useMessengerStore((state) => state.status);
  const notice = useMessengerStore((state) => state.notice);
  const [dialog, setDialog] = useState<RoomDialog>(null);
  const showingRoom = view === "room" && activeRoomId !== null;

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => useMessengerStore.getState().setNotice(null), NOTICE_MS);
    return () => window.clearTimeout(timer);
  }, [notice]);

  return (
    <section
      aria-label="HEYMUGANG TEAM 메신저"
      className={`fixed z-50 flex flex-col overflow-hidden bg-background text-foreground shadow-[0_18px_50px_-12px_rgba(91,33,182,0.45)] duration-150 animate-in fade-in-0 slide-in-from-bottom-2 max-sm:inset-0 sm:rounded-2xl sm:border sm:border-violet-200 dark:sm:border-violet-900/60 ${
        fullscreen ? "sm:inset-6" : "sm:right-5 sm:bottom-24 sm:h-[min(640px,calc(100dvh-8rem))] sm:w-[390px]"
      }`}
    >
      <header className="flex items-center gap-1 bg-[#DBC5FA] px-2 py-2 text-violet-950 dark:bg-violet-900/70 dark:text-violet-50">
        {showingRoom ? (
          <RoomHeader roomId={activeRoomId} onDialog={setDialog} />
        ) : (
          <>
            <h2 className={`${pixelFont.className} min-w-0 flex-1 truncate px-2 text-xs tracking-tight`}>HEYMUGANG TEAM</h2>
            <button type="button" className={iconButton} aria-label="새 그룹 대화" onClick={() => setDialog({ kind: "create" })}>
              <Plus aria-hidden="true" className="size-4" />
            </button>
          </>
        )}
        <button
          type="button"
          className={`${iconButton} max-sm:hidden`}
          aria-label={fullscreen ? "작은 창으로" : "전체 화면"}
          onClick={() => useMessengerStore.getState().setFullscreen(!fullscreen)}
        >
          {fullscreen ? <Minimize2 aria-hidden="true" className="size-4" /> : <Maximize2 aria-hidden="true" className="size-4" />}
        </button>
        <button type="button" className={iconButton} aria-label="최소화" onClick={() => onClose(false)}>
          <Minus aria-hidden="true" className="size-4" />
        </button>
        <button type="button" className={iconButton} aria-label="닫기" onClick={() => onClose(true)}>
          <X aria-hidden="true" className="size-4" />
        </button>
      </header>
      {status !== "ready" ? (
        <div className="flex flex-1 items-center justify-center p-6 text-sm text-muted-foreground" role="status">
          {status === "error" ? "메신저에 연결하지 못했습니다. 잠시 뒤 다시 연결합니다." : "메신저 연결 중…"}
        </div>
      ) : showingRoom ? (
        <RoomView key={activeRoomId} roomId={activeRoomId} />
      ) : (
        <RoomList />
      )}
      {notice && (
        <p
          role="status"
          className="pointer-events-none absolute inset-x-6 bottom-20 mx-auto w-fit max-w-[90%] rounded-full bg-zinc-900/90 px-3 py-1.5 text-center text-xs text-white shadow-lg dark:bg-zinc-100/95 dark:text-zinc-900"
        >
          {notice}
        </p>
      )}
      <RoomDialogs dialog={dialog} onClose={() => setDialog(null)} />
    </section>
  );
}

function RoomHeader({ roomId, onDialog }: { roomId: string; onDialog: (dialog: RoomDialog) => void }) {
  const room = useMessengerStore((state) => state.rooms[roomId]);
  const members = useMessengerStore((state) => state.members);
  const me = useMessengerStore((state) => state.me);
  const [menu, setMenu] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!menu) return;
    const close = (event: PointerEvent) => {
      if (!(event.target instanceof Node) || !menuRef.current?.contains(event.target)) setMenu(false);
    };
    document.addEventListener("pointerdown", close);
    return () => document.removeEventListener("pointerdown", close);
  }, [menu]);

  if (!room) return <div className="flex-1" />;
  const other = room.kind === "direct" ? members.find((m) => m.member_key !== me && room.member_keys.includes(m.member_key)) : undefined;
  const online = members.filter((m) => room.member_keys.includes(m.member_key) && m.online).length;
  const item = "flex w-full items-center gap-2 px-3 py-2 text-left text-sm hover:bg-muted";

  return (
    <>
      <button
        type="button"
        className={iconButton}
        aria-label="대화방 목록"
        onClick={() => useMessengerStore.getState().showList()}
      >
        <ChevronLeft aria-hidden="true" className="size-5" />
      </button>
      {other ? (
        <MemberAvatar character={other.character_key} name={other.display_name} online={other.online} size="sm" />
      ) : (
        <GroupAvatar size="sm" />
      )}
      <div className="min-w-0 flex-1 px-1">
        <h2 className="truncate text-sm leading-tight font-semibold">{room.name}</h2>
        <p className="truncate text-[11px] leading-tight text-violet-900/70 dark:text-violet-100/70">
          {room.kind === "direct"
            ? other?.online
              ? "근무 중"
              : "자리 비움"
            : `${room.member_keys.length}명 · 근무 중 ${online}명`}
        </p>
      </div>
      <div ref={menuRef} className="relative">
        <button
          type="button"
          className={iconButton}
          aria-label="대화방 설정"
          aria-expanded={menu}
          onClick={() => setMenu((value) => !value)}
        >
          <MoreVertical aria-hidden="true" className="size-4" />
        </button>
        {menu && (
          <div role="menu" className="absolute top-full right-0 z-20 mt-1 w-44 overflow-hidden rounded-xl border bg-background py-1 text-foreground shadow-lg">
            <button
              type="button"
              role="menuitem"
              className={item}
              onClick={() => {
                setMenu(false);
                void updateSettings(room.room_id, { pinned: !room.pinned });
              }}
            >
              {room.pinned ? <PinOff aria-hidden="true" className="size-4" /> : <Pin aria-hidden="true" className="size-4" />}
              {room.pinned ? "상단 고정 해제" : "상단 고정"}
            </button>
            <button
              type="button"
              role="menuitem"
              className={item}
              onClick={() => {
                setMenu(false);
                void updateSettings(room.room_id, { muted: !room.muted });
              }}
            >
              {room.muted ? <Bell aria-hidden="true" className="size-4" /> : <BellOff aria-hidden="true" className="size-4" />}
              {room.muted ? "알림 켜기" : "알림 끄기"}
            </button>
            {room.kind === "group" && (
              <>
                <button
                  type="button"
                  role="menuitem"
                  className={item}
                  onClick={() => {
                    setMenu(false);
                    onDialog({ kind: "rename", roomId: room.room_id });
                  }}
                >
                  <Pencil aria-hidden="true" className="size-4" />
                  이름 바꾸기
                </button>
                <button
                  type="button"
                  role="menuitem"
                  className={item}
                  onClick={() => {
                    setMenu(false);
                    onDialog({ kind: "invite", roomId: room.room_id });
                  }}
                >
                  <UserPlus aria-hidden="true" className="size-4" />
                  팀원 초대
                </button>
                <button
                  type="button"
                  role="menuitem"
                  className={`${item} text-rose-600`}
                  onClick={() => {
                    setMenu(false);
                    if (window.confirm(`'${room.name}' 대화방에서 나갈까요? 다시 초대되면 그때부터의 대화만 보입니다.`)) {
                      void leaveRoom(room.room_id);
                    }
                  }}
                >
                  <LogOut aria-hidden="true" className="size-4" />
                  나가기
                </button>
              </>
            )}
          </div>
        )}
      </div>
    </>
  );
}
