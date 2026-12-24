"use client";

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { CornerUpLeft, Pencil, SendHorizontal, X } from "lucide-react";
import { editMessage, notifyTyping, sendMessage } from "@/lib/messenger-actions";
import { MAX_BODY_LENGTH } from "@/lib/messenger-types";
import { useMessengerStore } from "@/store/messenger-store";

const MAX_HEIGHT_PX = 144;

/** 입력창: Enter 보내기, Shift+Enter 줄바꿈, Esc 답장·수정 취소(없으면 창 닫기). 작성 중 글은 방마다 유지됩니다. */
export function Composer({ roomId }: { roomId: string }) {
  const draft = useMessengerStore((state) => state.drafts[roomId] ?? "");
  const replyTo = useMessengerStore((state) => state.replyTo[roomId] ?? null);
  const editing = useMessengerStore((state) => state.editing[roomId] ?? null);
  const setDraft = useMessengerStore((state) => state.setDraft);
  const [edit, setEdit] = useState<{ id: number; text: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null);
  const value = editing ? (edit?.id === editing.message_id ? edit.text : editing.body) : draft;

  useEffect(() => {
    const element = area.current;
    if (!element) return;
    element.style.height = "auto";
    // border-box 이므로 위아래 테두리(1px씩)를 더해야 한 줄일 때 스크롤바가 생기지 않습니다.
    const height = element.scrollHeight + element.offsetHeight - element.clientHeight;
    element.style.height = `${Math.min(height, MAX_HEIGHT_PX)}px`;
    element.style.overflowY = height > MAX_HEIGHT_PX ? "auto" : "hidden";
  }, [value]);

  useEffect(() => {
    if (replyTo || editing) area.current?.focus();
  }, [replyTo, editing]);

  function cancelMode() {
    const state = useMessengerStore.getState();
    state.setReplyTo(roomId, null);
    state.setEditing(roomId, null);
    setEdit(null);
  }

  async function submit() {
    if (editing) {
      const text = value.trim();
      if (!text || saving) return;
      if (text === editing.body) return cancelMode();
      setSaving(true);
      const ok = await editMessage(editing, text);
      setSaving(false);
      if (ok) cancelMode();
      return;
    }
    if (!draft.trim()) return;
    sendMessage(roomId, draft);
    setDraft(roomId, "");
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // 한글 입력 조합 중의 Enter 는 글자 확정이므로 보내지 않습니다.
    if (event.nativeEvent.isComposing || event.keyCode === 229) return;
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submit();
    } else if (event.key === "Escape" && (replyTo || editing)) {
      event.preventDefault();
      event.stopPropagation();
      cancelMode();
    }
  }

  return (
    <div className="border-t border-violet-100 bg-background/95 p-2 dark:border-violet-900/40">
      {(replyTo || editing) && (
        <div className="mb-1.5 flex items-center gap-2 rounded-lg bg-violet-50 px-2 py-1 text-xs text-violet-900 dark:bg-violet-950/50 dark:text-violet-100">
          {editing ? <Pencil aria-hidden="true" className="size-3.5 shrink-0" /> : <CornerUpLeft aria-hidden="true" className="size-3.5 shrink-0" />}
          <span className="min-w-0 flex-1 truncate">
            {editing ? "메시지 수정" : `${replyTo?.sender_name}에게 답장: ${replyTo?.body}`}
          </span>
          <button type="button" aria-label="취소" onClick={cancelMode} className="rounded p-0.5 hover:bg-violet-100 dark:hover:bg-violet-900">
            <X aria-hidden="true" className="size-3.5" />
          </button>
        </div>
      )}
      <div className="flex items-end gap-2">
        <label htmlFor={`messenger-input-${roomId}`} className="sr-only">
          메시지 입력
        </label>
        <textarea
          id={`messenger-input-${roomId}`}
          ref={area}
          rows={1}
          value={value}
          maxLength={MAX_BODY_LENGTH}
          placeholder="메시지 입력"
          title="Enter 보내기 · Shift+Enter 줄바꿈 · Esc 닫기"
          onChange={(event) => {
            if (editing) setEdit({ id: editing.message_id, text: event.target.value });
            else {
              setDraft(roomId, event.target.value);
              if (event.target.value.trim()) notifyTyping(roomId);
            }
          }}
          onKeyDown={onKeyDown}
          className="max-h-36 min-h-9 flex-1 resize-none rounded-2xl border border-violet-200 bg-background px-3 py-2 text-sm leading-5 outline-none placeholder:text-muted-foreground/70 focus-visible:border-violet-400 focus-visible:ring-2 focus-visible:ring-violet-300/50 dark:border-violet-800/60"
        />
        <button
          type="button"
          onClick={() => void submit()}
          disabled={!value.trim() || saving}
          aria-label={editing ? "수정 저장" : "보내기"}
          className="inline-flex size-9 shrink-0 items-center justify-center rounded-full bg-[#DBC5FA] text-violet-950 shadow-sm transition-colors hover:bg-[#cdb0f7] disabled:opacity-40"
        >
          <SendHorizontal aria-hidden="true" className="size-4" />
        </button>
      </div>
    </div>
  );
}
