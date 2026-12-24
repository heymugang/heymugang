"use client";

import { useEffect, useRef, useState, useSyncExternalStore, type PointerEvent as ReactPointerEvent } from "react";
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
  Search,
  UserPlus,
  X,
} from "lucide-react";
import { GroupAvatar, MemberAvatar } from "@/components/messenger/member-avatar";
import { RoomDialogs, type RoomDialog } from "@/components/messenger/room-dialogs";
import { RoomList } from "@/components/messenger/room-list";
import { RoomView } from "@/components/messenger/room-view";
import { SearchPanel } from "@/components/messenger/search-panel";
import { leaveRoom, updateSettings } from "@/lib/messenger-actions";
import { pixelFont } from "@/lib/pixel-font";
import { useMessengerStore, type MessengerFrame } from "@/store/messenger-store";

const NOTICE_MS = 3500;
const iconButton =
  "inline-flex size-9 shrink-0 items-center justify-center rounded-full text-violet-900/80 outline-none hover:bg-white/50 focus-visible:ring-2 focus-visible:ring-violet-500 dark:text-violet-100 dark:hover:bg-white/10";

/** PC 창 크기 제한(px). 화면이 더 작으면 화면에 맞춥니다 */
const MIN_WIDTH = 400;
const MIN_HEIGHT = 440;
const MAX_WIDTH = 1200;
const EDGE = 8;
/** Tailwind sm 기준과 같게 맞춰 PC/모바일 화면 클래스와 어긋나지 않게 합니다 */
const DESKTOP_QUERY = "(min-width: 640px)";

type DragMode = "move" | "n" | "s" | "e" | "w" | "ne" | "nw" | "se" | "sw";
type Drag = { mode: DragMode; x: number; y: number; start: MessengerFrame };

const HANDLES: { mode: Exclude<DragMode, "move">; className: string }[] = [
  { mode: "n", className: "inset-x-5 top-0 h-1.5 cursor-ns-resize" },
  { mode: "s", className: "inset-x-5 bottom-0 h-1.5 cursor-ns-resize" },
  { mode: "w", className: "inset-y-5 left-0 w-1.5 cursor-ew-resize" },
  { mode: "e", className: "inset-y-5 right-0 w-1.5 cursor-ew-resize" },
  // 둥근 모서리에 잘리는 부분이 있어 모서리 손잡이는 조금 크게 잡습니다.
  { mode: "nw", className: "top-0 left-0 size-5 cursor-nwse-resize" },
  { mode: "ne", className: "top-0 right-0 size-5 cursor-nesw-resize" },
  { mode: "sw", className: "bottom-0 left-0 size-5 cursor-nesw-resize" },
  { mode: "se", className: "right-0 bottom-0 size-5 cursor-nwse-resize" },
];

function subscribeViewport(onChange: () => void) {
  window.addEventListener("resize", onChange);
  return () => window.removeEventListener("resize", onChange);
}

/** 스크롤바를 뺀 실제 보이는 영역 */
const viewportSize = () => ({ width: document.documentElement.clientWidth, height: document.documentElement.clientHeight });
const viewportKey = () => {
  const { width, height } = viewportSize();
  return `${width}x${height}x${window.matchMedia(DESKTOP_QUERY).matches ? 1 : 0}`;
};

/** 브라우저 창 크기(px)와 PC 여부. 바뀌면 다시 그려 메신저 창을 화면 안으로 맞춥니다 */
function useViewport() {
  const [width, height, desktop] = useSyncExternalStore(subscribeViewport, viewportKey, () => "0x0x0").split("x").map(Number);
  return { width, height, desktop: desktop === 1 };
}

const limit = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value));

/** 기본 위치: 오른쪽 아래 떠 있는 버튼 바로 위 */
function defaultFrame(vw: number, vh: number): MessengerFrame {
  const width = 420;
  const height = Math.min(680, vh - 128);
  return { left: vw - 20 - width, top: vh - 96 - height, width, height };
}

/** 최소·최대 크기를 지키고 창 전체가 화면 안에 있도록 맞춥니다 */
function fitFrame(frame: MessengerFrame, vw: number, vh: number): MessengerFrame {
  const roomW = vw - EDGE * 2;
  const roomH = vh - EDGE * 2;
  const width = Math.max(Math.min(frame.width, MAX_WIDTH, roomW), Math.min(MIN_WIDTH, roomW));
  const height = Math.max(Math.min(frame.height, roomH), Math.min(MIN_HEIGHT, roomH));
  return {
    width,
    height,
    left: limit(frame.left, EDGE, vw - EDGE - width),
    top: limit(frame.top, EDGE, vh - EDGE - height),
  };
}

/** 끌기 시작 위치에서 dx, dy 만큼 움직였을 때의 창 */
function dragFrame({ mode, start }: Drag, dx: number, dy: number, vw: number, vh: number): MessengerFrame {
  if (mode === "move") return fitFrame({ ...start, left: start.left + dx, top: start.top + dy }, vw, vh);
  const right = start.left + start.width;
  const bottom = start.top + start.height;
  const maxW = Math.min(MAX_WIDTH, vw - EDGE * 2);
  const maxH = vh - EDGE * 2;
  let { left, top, width, height } = start;
  if (mode.includes("e")) width = limit(start.width + dx, MIN_WIDTH, Math.min(maxW, vw - EDGE - start.left));
  if (mode.includes("w")) {
    width = limit(start.width - dx, MIN_WIDTH, Math.min(maxW, right - EDGE));
    left = right - width;
  }
  if (mode.includes("s")) height = limit(start.height + dy, MIN_HEIGHT, Math.min(maxH, vh - EDGE - start.top));
  if (mode.includes("n")) {
    height = limit(start.height - dy, MIN_HEIGHT, Math.min(maxH, bottom - EDGE));
    top = bottom - height;
  }
  return fitFrame({ left, top, width, height }, vw, vh);
}

/**
 * 메신저 창. PC: 제목 표시줄로 옮기고 테두리·모서리로 크기 조절, 최대화·복원.
 * 모바일: 전체 화면. 마지막 위치·크기는 메모리(store)에 두고 다시 열 때 씁니다.
 */
export function MessengerWindow({ onClose }: { onClose: (resetView: boolean) => void }) {
  const view = useMessengerStore((state) => state.view);
  const activeRoomId = useMessengerStore((state) => state.activeRoomId);
  const maximized = useMessengerStore((state) => state.maximized);
  const frame = useMessengerStore((state) => state.frame);
  const status = useMessengerStore((state) => state.status);
  const notice = useMessengerStore((state) => state.notice);
  const searchOpen = useMessengerStore((state) => state.searchOpen);
  const [dialog, setDialog] = useState<RoomDialog>(null);
  const showingRoom = view === "room" && activeRoomId !== null;
  const viewport = useViewport();
  const desktop = viewport.desktop;
  const rect = fitFrame(frame ?? defaultFrame(viewport.width, viewport.height), viewport.width, viewport.height);
  const floating = desktop && !maximized;
  const drag = useRef<Drag | null>(null);

  const startDrag = (event: ReactPointerEvent<HTMLElement>) => {
    const mode = event.currentTarget.dataset.dragHandle as DragMode | undefined;
    if (!mode || !floating || event.button !== 0) return;
    if (mode === "move" && event.target instanceof Element && event.target.closest("button, a, input, [role='menu']")) return;
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { mode, x: event.clientX, y: event.clientY, start: rect };
  };
  const moveDrag = (event: ReactPointerEvent<HTMLElement>) => {
    const current = drag.current;
    if (!current) return;
    const { width, height } = viewportSize();
    const next = dragFrame(current, event.clientX - current.x, event.clientY - current.y, width, height);
    useMessengerStore.getState().setFrame(next);
  };
  const endDrag = () => {
    drag.current = null;
  };

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => useMessengerStore.getState().setNotice(null), NOTICE_MS);
    return () => window.clearTimeout(timer);
  }, [notice]);

  return (
    <section
      aria-label="HEYMUGANG TEAM 메신저"
      className={`fixed z-50 flex flex-col overflow-hidden bg-background text-foreground shadow-[0_18px_50px_-12px_rgba(91,33,182,0.45)] duration-150 animate-in fade-in-0 slide-in-from-bottom-2 max-sm:inset-0 sm:rounded-2xl sm:border sm:border-violet-200 dark:sm:border-violet-900/60 ${
        desktop && maximized ? "sm:inset-3" : ""
      }`}
      style={floating ? { left: rect.left, top: rect.top, width: rect.width, height: rect.height } : undefined}
      data-maximized={maximized && desktop ? "true" : undefined}
    >
      <header
        className={`flex shrink-0 items-center gap-1 bg-[#DBC5FA] px-2 py-2 text-violet-950 select-none dark:bg-violet-900/70 dark:text-violet-50 ${
          floating ? "cursor-move touch-none" : ""
        }`}
        data-drag-handle="move"
        onPointerDown={startDrag}
        onPointerMove={moveDrag}
        onPointerUp={endDrag}
        onPointerCancel={endDrag}
      >
        {showingRoom ? (
          <RoomHeader roomId={activeRoomId} onDialog={setDialog} />
        ) : (
          <>
            <h2 className={`${pixelFont.className} min-w-0 flex-1 truncate px-2 text-sm tracking-tight`}>HEYMUGANG TEAM</h2>
            <button type="button" className={iconButton} aria-label="새 그룹 대화" onClick={() => setDialog({ kind: "create" })}>
              <Plus aria-hidden="true" className="size-5" />
            </button>
          </>
        )}
        <button
          type="button"
          className={`${iconButton} ${searchOpen ? "bg-white/60 dark:bg-white/15" : ""}`}
          aria-label={searchOpen ? "검색 닫기" : "메시지 검색"}
          aria-pressed={searchOpen}
          disabled={status !== "ready"}
          onClick={() => useMessengerStore.getState().setSearchOpen(!searchOpen)}
        >
          <Search aria-hidden="true" className="size-5" />
        </button>
        <button
          type="button"
          className={`${iconButton} max-sm:hidden`}
          aria-label={maximized ? "이전 크기로 복원" : "최대화"}
          onClick={() => useMessengerStore.getState().setMaximized(!maximized)}
        >
          {maximized ? <Minimize2 aria-hidden="true" className="size-5" /> : <Maximize2 aria-hidden="true" className="size-5" />}
        </button>
        <button type="button" className={iconButton} aria-label="최소화" onClick={() => onClose(false)}>
          <Minus aria-hidden="true" className="size-5" />
        </button>
        <button type="button" className={iconButton} aria-label="닫기" onClick={() => onClose(true)}>
          <X aria-hidden="true" className="size-5" />
        </button>
      </header>
      {status !== "ready" ? (
        <div className="flex flex-1 items-center justify-center p-6 text-[15px] text-muted-foreground" role="status">
          {status === "error" ? "메신저에 연결하지 못했습니다. 잠시 뒤 다시 연결합니다." : "메신저 연결 중…"}
        </div>
      ) : searchOpen ? (
        <SearchPanel key={showingRoom ? activeRoomId : "all"} />
      ) : showingRoom ? (
        <RoomView key={activeRoomId} roomId={activeRoomId} />
      ) : (
        <RoomList />
      )}
      {notice && (
        <p
          role="status"
          className="pointer-events-none absolute inset-x-6 bottom-20 mx-auto w-fit max-w-[90%] rounded-full bg-zinc-900/90 px-3 py-1.5 text-center text-[13px] text-white shadow-lg dark:bg-zinc-100/95 dark:text-zinc-900"
        >
          {notice}
        </p>
      )}
      <RoomDialogs dialog={dialog} onClose={() => setDialog(null)} />
      {floating &&
        HANDLES.map((handle) => (
          <span
            key={handle.mode}
            aria-hidden="true"
            data-drag-handle={handle.mode}
            className={`absolute z-30 touch-none ${handle.className}`}
            onPointerDown={startDrag}
            onPointerMove={moveDrag}
            onPointerUp={endDrag}
            onPointerCancel={endDrag}
          />
        ))}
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
  const item = "flex w-full items-center gap-2 px-3 py-2.5 text-left text-[15px] hover:bg-muted";

  return (
    <>
      <button
        type="button"
        className={iconButton}
        aria-label="대화방 목록"
        onClick={() => useMessengerStore.getState().showList()}
      >
        <ChevronLeft aria-hidden="true" className="size-6" />
      </button>
      {other ? (
        <MemberAvatar character={other.character_key} name={other.display_name} online={other.online} size="md" />
      ) : (
        <GroupAvatar size="md" />
      )}
      <div className="min-w-0 flex-1 px-1">
        <h2 className="truncate text-base leading-tight font-semibold">{room.name}</h2>
        <p className="truncate text-[13px] leading-tight text-violet-900/70 dark:text-violet-100/70">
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
          <MoreVertical aria-hidden="true" className="size-5" />
        </button>
        {menu && (
          <div role="menu" className="absolute top-full right-0 z-20 mt-1 w-52 overflow-hidden rounded-xl border bg-background py-1 text-foreground shadow-lg">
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
