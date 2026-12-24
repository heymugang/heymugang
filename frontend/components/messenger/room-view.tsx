"use client";

import { Fragment, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { ArrowDown } from "lucide-react";
import { Composer } from "@/components/messenger/composer";
import { MessageBubble, PendingBubble } from "@/components/messenger/message-bubble";
import { loadOlder, markRead } from "@/lib/messenger-actions";
import { dayKey, formatDay } from "@/lib/messenger-format";
import type { MessengerMessage } from "@/lib/messenger-types";
import { useMessengerStore } from "@/store/messenger-store";

const BOTTOM_SLACK_PX = 48;
const TOP_LOAD_PX = 120;
const GROUP_GAP_MS = 5 * 60 * 1000;
const NO_MESSAGES: MessengerMessage[] = [];
const NO_PENDING: never[] = [];

function startsGroup(previous: MessengerMessage | undefined, message: MessengerMessage): boolean {
  if (!previous || previous.sender_key !== message.sender_key) return true;
  if (dayKey(previous.created_at) !== dayKey(message.created_at)) return true;
  return new Date(message.created_at).getTime() - new Date(previous.created_at).getTime() > GROUP_GAP_MS;
}

export function RoomView({ roomId }: { roomId: string }) {
  const room = useMessengerStore((state) => state.rooms[roomId]);
  const items = useMessengerStore((state) => state.messages[roomId]?.items ?? NO_MESSAGES);
  const hasMore = useMessengerStore((state) => state.messages[roomId]?.hasMore ?? true);
  const loaded = useMessengerStore((state) => state.messages[roomId]?.loaded ?? false);
  const loading = useMessengerStore((state) => state.messages[roomId]?.loading ?? false);
  const pending = useMessengerStore((state) => state.pending[roomId] ?? NO_PENDING);
  const reads = useMessengerStore((state) => state.reads[roomId]);
  const typingKeys = useMessengerStore((state) => state.typing[roomId]);
  const members = useMessengerStore((state) => state.members);
  const me = useMessengerStore((state) => state.me);
  const open = useMessengerStore((state) => state.open);
  const [menuId, setMenuId] = useState<number | null>(null);
  const [atBottom, setAtBottom] = useState(true);
  const [visible, setVisible] = useState(true);
  const list = useRef<HTMLDivElement>(null);
  const anchor = useRef<{ firstId: number | undefined; height: number; restored: boolean }>({
    firstId: undefined,
    height: 0,
    restored: false,
  });

  const typingNames = useMemo(() => {
    const names = new Map(members.map((m) => [m.member_key, m.display_name]));
    return (typingKeys ?? []).map((key) => names.get(key) ?? "팀원");
  }, [members, typingKeys]);

  // 스크롤: 처음엔 저장된 위치(없으면 맨 아래), 이전 기록을 위에 붙일 땐 보던 자리 유지, 맨 아래에 있으면 새 메시지를 따라감
  useLayoutEffect(() => {
    const element = list.current;
    if (!element || !loaded) return;
    const state = anchor.current;
    const firstId = items[0]?.message_id;
    if (!state.restored) {
      const saved = useMessengerStore.getState().scroll[roomId] ?? 0;
      element.scrollTop = element.scrollHeight - element.clientHeight - saved;
      state.restored = true;
    } else if (state.firstId !== undefined && firstId !== undefined && firstId < state.firstId) {
      element.scrollTop += element.scrollHeight - state.height;
    } else if (atBottom) {
      element.scrollTop = element.scrollHeight;
    }
    state.firstId = firstId;
    state.height = element.scrollHeight;
  }, [items, pending, loaded, roomId, atBottom, typingNames.length]);

  const onScroll = useCallback(() => {
    const element = list.current;
    if (!element) return;
    const fromBottom = element.scrollHeight - element.scrollTop - element.clientHeight;
    anchor.current.height = element.scrollHeight;
    setAtBottom(fromBottom < BOTTOM_SLACK_PX);
    useMessengerStore.getState().setScroll(roomId, fromBottom < BOTTOM_SLACK_PX ? 0 : fromBottom);
    if (element.scrollTop < TOP_LOAD_PX && hasMore && loaded && !loading) void loadOlder(roomId);
  }, [roomId, hasMore, loaded, loading]);

  useEffect(() => {
    const update = () => setVisible(document.visibilityState === "visible");
    document.addEventListener("visibilitychange", update);
    return () => document.removeEventListener("visibilitychange", update);
  }, []);

  // 창이 열려 있고, 탭이 보이고, 맨 아래까지 보고 있을 때만 읽음 처리
  const lastId = items.at(-1)?.message_id;
  useEffect(() => {
    if (open && visible && atBottom && lastId !== undefined) markRead(roomId, lastId);
  }, [open, visible, atBottom, lastId, roomId]);

  useEffect(() => {
    if (menuId === null) return;
    const close = (event: PointerEvent) => {
      if (!(event.target instanceof Element) || !event.target.closest('[role="toolbar"]')) setMenuId(null);
    };
    document.addEventListener("pointerdown", close);
    return () => document.removeEventListener("pointerdown", close);
  }, [menuId]);

  if (!room) return null;
  const others = room.member_keys.filter((key) => key !== me);

  function unread(message: MessengerMessage): number {
    if (message.deleted) return 0;
    return room.member_keys.filter((key) => key !== message.sender_key && (reads?.[key] ?? 0) < message.message_id).length;
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="relative min-h-0 flex-1">
        <div
          ref={list}
          onScroll={onScroll}
          className="absolute inset-0 overflow-y-auto overscroll-contain py-2"
          role="log"
          aria-live="polite"
          aria-label={`${room.name} 대화`}
        >
          {loaded && !hasMore && (
            <p className="px-4 py-3 text-center text-[11px] text-muted-foreground">
              {room.kind === "direct" && others.length === 0
                ? "대화 상대가 더 이상 팀에 없습니다."
                : "여기서부터 볼 수 있는 대화입니다."}
            </p>
          )}
          {(loading || !loaded) && <p className="py-3 text-center text-xs text-muted-foreground">불러오는 중…</p>}
          {items.map((message, index) => {
            const previous = items[index - 1];
            const newDay = !previous || dayKey(previous.created_at) !== dayKey(message.created_at);
            return (
              <Fragment key={message.message_id}>
                {newDay && (
                  <div className="my-2 flex justify-center">
                    <span className="rounded-full bg-muted px-3 py-0.5 text-[11px] text-muted-foreground">
                      {formatDay(message.created_at)}
                    </span>
                  </div>
                )}
                <MessageBubble
                  message={message}
                  showSender={startsGroup(previous, message)}
                  unread={unread(message)}
                  menuOpen={menuId === message.message_id}
                  onMenu={(next) => setMenuId(next ? message.message_id : null)}
                  onEdit={(target) => useMessengerStore.getState().setEditing(roomId, target)}
                />
              </Fragment>
            );
          })}
          {pending.map((item) => (
            <PendingBubble key={item.client_message_id} pending={item} />
          ))}
          {typingNames.length > 0 && (
            <p className="flex items-center gap-1.5 px-4 pt-2 text-xs text-muted-foreground">
              <span aria-hidden="true" className="flex gap-0.5">
                <span className="size-1.5 animate-pulse rounded-full bg-violet-400" />
                <span className="size-1.5 animate-pulse rounded-full bg-violet-400 [animation-delay:150ms]" />
                <span className="size-1.5 animate-pulse rounded-full bg-violet-400 [animation-delay:300ms]" />
              </span>
              {typingNames.join(", ")} 입력 중…
            </p>
          )}
        </div>
        {!atBottom && (
          <button
            type="button"
            aria-label="최근 메시지로 이동"
            onClick={() => {
              const element = list.current;
              if (element) element.scrollTop = element.scrollHeight;
            }}
            className="absolute right-3 bottom-3 inline-flex size-9 items-center justify-center rounded-full border border-violet-200 bg-background/95 text-violet-700 shadow-md hover:bg-violet-50 dark:border-violet-800 dark:text-violet-200"
          >
            <ArrowDown aria-hidden="true" className="size-4" />
          </button>
        )}
      </div>
      <Composer roomId={roomId} />
    </div>
  );
}
