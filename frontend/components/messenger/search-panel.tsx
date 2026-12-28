"use client";

import { useEffect, useRef, useState } from "react";
import { Loader2, Paperclip, Search } from "lucide-react";
import { MemberAvatar } from "@/components/messenger/member-avatar";
import { jumpToMessage, searchMessages } from "@/lib/messenger-actions";
import { formatListTime, splitByTokens } from "@/lib/messenger-format";
import { MAX_SEARCH_LENGTH, type MessengerMessage } from "@/lib/messenger-types";
import { useMessengerStore } from "@/store/messenger-store";

const DEBOUNCE_MS = 300;
const SNIPPET_RADIUS = 40;

type Results = { query: string; scope: string; messages: MessengerMessage[] } | null;

/** 검색어가 보이도록 앞뒤를 잘라 보여 줍니다. */
function snippet(body: string, query: string): string {
  const index = body.toLowerCase().indexOf(query.toLowerCase());
  if (index < 0 || body.length <= SNIPPET_RADIUS * 2) return body;
  const start = Math.max(0, index - SNIPPET_RADIUS);
  return `${start > 0 ? "…" : ""}${body.slice(start, index + query.length + SNIPPET_RADIUS)}…`;
}

function Highlight({ text, query }: { text: string; query: string }) {
  return (
    <>
      {splitByTokens(text, [query]).map((part, index) =>
        part.match ? (
          <mark key={index} className="rounded bg-[#DBC5FA] px-0.5 text-violet-950">
            {part.text}
          </mark>
        ) : (
          <span key={index}>{part.text}</span>
        ),
      )}
    </>
  );
}

/** 메시지 검색: 내가 볼 수 있는 기록(참여 중인 방, 참여한 시각 이후)만 백엔드가 찾아 줍니다. */
export function SearchPanel() {
  const rooms = useMessengerStore((state) => state.rooms);
  const activeRoomId = useMessengerStore((state) => (state.view === "room" ? state.activeRoomId : null));
  const [text, setText] = useState("");
  const [roomOnly, setRoomOnly] = useState(activeRoomId !== null);
  const [results, setResults] = useState<Results>(null);
  const input = useRef<HTMLInputElement>(null);
  const query = text.trim();
  const scopeRoom = roomOnly && activeRoomId ? activeRoomId : null;
  const scope = scopeRoom ?? "all";
  const searching = query !== "" && (results?.query !== query || results.scope !== scope);

  useEffect(() => {
    input.current?.focus();
  }, []);

  useEffect(() => {
    if (!query) return;
    let alive = true;
    const timer = window.setTimeout(async () => {
      const messages = await searchMessages(query, scopeRoom);
      if (alive) setResults({ query, scope: scopeRoom ?? "all", messages: messages ?? [] });
    }, DEBOUNCE_MS);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [query, scopeRoom]);

  const shown = query && results?.query === query && results.scope === scope ? results.messages : [];

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="border-b border-violet-100 p-2 dark:border-violet-900/40">
        <div className="flex items-center gap-2 rounded-full border border-violet-200 px-3 focus-within:border-violet-400 focus-within:ring-2 focus-within:ring-violet-300/50 dark:border-violet-800/60">
          <Search aria-hidden="true" className="size-5 shrink-0 text-muted-foreground" />
          <label htmlFor="messenger-search" className="sr-only">
            메시지 검색
          </label>
          <input
            id="messenger-search"
            ref={input}
            type="search"
            value={text}
            maxLength={MAX_SEARCH_LENGTH}
            placeholder="메시지·파일 이름 검색"
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.preventDefault();
                event.stopPropagation();
                useMessengerStore.getState().setSearchOpen(false);
              }
            }}
            className="h-10 min-w-0 flex-1 bg-transparent text-[15px] outline-none placeholder:text-muted-foreground/70"
          />
          {searching && <Loader2 aria-hidden="true" className="size-5 shrink-0 animate-spin text-violet-500" />}
        </div>
        {activeRoomId && (
          <div className="mt-2 flex gap-1 text-[13px]" role="radiogroup" aria-label="검색 범위">
            {[
              { value: false, label: "모든 대화방" },
              { value: true, label: `이 방 (${rooms[activeRoomId]?.name ?? ""})` },
            ].map((option) => (
              <button
                key={option.label}
                type="button"
                role="radio"
                aria-checked={roomOnly === option.value}
                onClick={() => setRoomOnly(option.value)}
                className={`max-w-[60%] truncate rounded-full px-2.5 py-1 ${
                  roomOnly === option.value
                    ? "bg-[#DBC5FA] font-medium text-violet-950"
                    : "bg-muted text-muted-foreground hover:text-foreground"
                }`}
              >
                {option.label}
              </button>
            ))}
          </div>
        )}
      </div>
      <ul className="min-h-0 flex-1 overflow-y-auto py-1" aria-label="검색 결과" aria-busy={searching}>
        {shown.map((message) => (
          <li key={message.message_id}>
            <button
              type="button"
              onClick={() => jumpToMessage(message.room_id, message.message_id)}
              className="flex w-full items-start gap-2.5 px-3 py-2 text-left outline-none hover:bg-violet-50/70 focus-visible:bg-violet-50 dark:hover:bg-violet-950/30"
            >
              <MemberAvatar character={message.sender_character_key} name={message.sender_name} size="sm" />
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-1 text-[13px]">
                  <span className="truncate text-base font-semibold">{message.sender_name}</span>
                  <span className="truncate text-muted-foreground">· {rooms[message.room_id]?.name ?? "대화방"}</span>
                  <span className="ml-auto shrink-0 text-xs text-muted-foreground">{formatListTime(message.created_at)}</span>
                </span>
                {message.body && (
                  <span className="mt-0.5 line-clamp-2 text-[15px] break-words text-foreground/85">
                    <Highlight text={snippet(message.body, query)} query={query} />
                  </span>
                )}
                {message.attachment && (
                  <span className="mt-0.5 flex items-center gap-1 text-[13px] text-muted-foreground">
                    <Paperclip aria-hidden="true" className="size-3.5 shrink-0" />
                    <span className="truncate">
                      <Highlight text={message.attachment.file_name} query={query} />
                    </span>
                  </span>
                )}
              </span>
            </button>
          </li>
        ))}
        {!query && (
          <li className="px-4 py-10 text-center text-[13px] text-muted-foreground">
            내가 참여한 대화방에서, 참여한 뒤의 대화만 검색됩니다.
          </li>
        )}
        {query && !searching && shown.length === 0 && (
          <li className="px-4 py-10 text-center text-[15px] text-muted-foreground">검색 결과가 없습니다.</li>
        )}
      </ul>
    </div>
  );
}
