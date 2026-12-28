"use client";

import { useEffect, useMemo, useRef, useState, type ClipboardEvent, type KeyboardEvent } from "react";
import { CornerUpLeft, FileText, Paperclip, Pencil, SendHorizontal, X } from "lucide-react";
import { MemberAvatar } from "@/components/messenger/member-avatar";
import { attachFile, editMessage, notifyTyping, sendMessage } from "@/lib/messenger-actions";
import { formatBytes } from "@/lib/messenger-format";
import { ATTACHMENT_ACCEPT, MAX_BODY_LENGTH, type MessengerMember } from "@/lib/messenger-types";
import { useMessengerStore } from "@/store/messenger-store";

const MAX_HEIGHT_PX = 144;
const MAX_SUGGESTIONS = 6;
// 커서 바로 앞의 "@이름" (공백 없이) — 멘션 자동 완성
const MENTION_QUERY = /(^|\s)@([^\s@]{0,20})$/;
const NO_MEMBERS: MessengerMember[] = [];

/**
 * 입력창: Enter 보내기, Shift+Enter 줄바꿈, Esc 답장·수정·멘션 목록 닫기(없으면 창 닫기).
 * 작성 중 글과 첨부는 방마다 유지됩니다. Ctrl+V 로 스크린샷을 붙여 넣을 수 있고, @ 를 입력하면 팀원 목록이 나옵니다.
 */
export function Composer({ roomId }: { roomId: string }) {
  const draft = useMessengerStore((state) => state.drafts[roomId] ?? "");
  const replyTo = useMessengerStore((state) => state.replyTo[roomId] ?? null);
  const editing = useMessengerStore((state) => state.editing[roomId] ?? null);
  const attachment = useMessengerStore((state) => state.attachments[roomId] ?? null);
  const roomMembers = useMessengerStore((state) => state.rooms[roomId]?.member_keys);
  const members = useMessengerStore((state) => state.members);
  const me = useMessengerStore((state) => state.me);
  const setDraft = useMessengerStore((state) => state.setDraft);
  const [edit, setEdit] = useState<{ id: number; text: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const [caret, setCaret] = useState(0);
  const [picked, setPicked] = useState(0);
  const [mentionClosed, setMentionClosed] = useState<string | null>(null);
  const area = useRef<HTMLTextAreaElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const value = editing ? (edit?.id === editing.message_id ? edit.text : editing.body) : draft;
  const canSend = editing ? Boolean(value.trim() || editing.attachment) : Boolean(value.trim() || attachment);

  // 멘션 후보: 이 방 참여자(나 제외) 중 입력한 글자로 시작하거나 포함하는 팀원
  const candidates = useMemo(() => {
    if (!roomMembers) return NO_MEMBERS;
    return members.filter((m) => m.member_key !== me && roomMembers.includes(m.member_key));
  }, [members, me, roomMembers]);
  const match = MENTION_QUERY.exec(value.slice(0, caret));
  const query = match ? match[2] : null;
  const suggestions =
    query === null || mentionClosed === `${caret}:${query}`
      ? NO_MEMBERS
      : candidates
          .filter((m) => m.display_name.toLowerCase().includes(query.toLowerCase()))
          .sort((a, b) => Number(!a.display_name.startsWith(query)) - Number(!b.display_name.startsWith(query)))
          .slice(0, MAX_SUGGESTIONS);
  const active = suggestions.length ? Math.min(picked, suggestions.length - 1) : 0;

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

  function setText(text: string) {
    if (editing) setEdit({ id: editing.message_id, text });
    else {
      setDraft(roomId, text);
      if (text.trim()) notifyTyping(roomId);
    }
  }

  function chooseMention(member: MessengerMember) {
    const before = value.slice(0, caret).replace(MENTION_QUERY, (_, space: string) => `${space}@${member.display_name} `);
    const next = before + value.slice(caret);
    setText(next);
    setPicked(0);
    window.requestAnimationFrame(() => {
      const element = area.current;
      if (!element) return;
      element.focus();
      element.setSelectionRange(before.length, before.length);
      setCaret(before.length);
    });
  }

  async function submit() {
    if (editing) {
      const text = value.trim();
      if (!canSend || saving) return;
      if (text === editing.body) return cancelMode();
      setSaving(true);
      const ok = await editMessage(editing, text);
      setSaving(false);
      if (ok) cancelMode();
      return;
    }
    if (sendMessage(roomId, draft)) setDraft(roomId, "");
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // 한글 입력 조합 중의 Enter 는 글자 확정이므로 보내지 않습니다.
    if (event.nativeEvent.isComposing || event.keyCode === 229) return;
    if (suggestions.length) {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        const step = event.key === "ArrowDown" ? 1 : -1;
        setPicked((active + step + suggestions.length) % suggestions.length);
        return;
      }
      if (event.key === "Enter" || event.key === "Tab") {
        event.preventDefault();
        chooseMention(suggestions[active]);
        return;
      }
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        setMentionClosed(`${caret}:${query}`);
        return;
      }
    }
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submit();
    } else if (event.key === "Escape" && (replyTo || editing)) {
      event.preventDefault();
      event.stopPropagation();
      cancelMode();
    }
  }

  function onPaste(event: ClipboardEvent<HTMLTextAreaElement>) {
    // Ctrl+V: 클립보드에 파일(스크린샷 등)이 있으면 첨부로, 글만 있으면 그대로 붙여 넣기
    if (editing) return;
    const file = Array.from(event.clipboardData.files)[0];
    if (!file) return;
    event.preventDefault();
    void attachFile(roomId, file, true);
  }

  return (
    <div className="relative border-t border-violet-100 bg-background/95 p-2 dark:border-violet-900/40">
      {suggestions.length > 0 && (
        <ul
          role="listbox"
          aria-label="멘션할 팀원"
          className="absolute right-2 bottom-full left-2 z-20 mb-1 overflow-hidden rounded-xl border border-violet-100 bg-background py-1 shadow-lg dark:border-violet-900/60"
        >
          {suggestions.map((member, index) => (
            <li key={member.member_key} role="option" aria-selected={index === active}>
              <button
                type="button"
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => chooseMention(member)}
                className={`flex w-full items-center gap-2 px-3 py-2 text-left text-base ${
                  index === active ? "bg-violet-50 dark:bg-violet-950/50" : "hover:bg-muted"
                }`}
              >
                <MemberAvatar character={member.character_key} name={member.display_name} online={member.online} size="sm" />
                <span className="font-medium">{member.display_name}</span>
                <span className="ml-auto text-xs text-muted-foreground uppercase">{member.role}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {(replyTo || editing) && (
        <div className="mb-1.5 flex items-center gap-2 rounded-lg bg-violet-50 px-2 py-1.5 text-[13px] text-violet-900 dark:bg-violet-950/50 dark:text-violet-100">
          {editing ? <Pencil aria-hidden="true" className="size-4 shrink-0" /> : <CornerUpLeft aria-hidden="true" className="size-4 shrink-0" />}
          <span className="min-w-0 flex-1 truncate">
            {editing
              ? "메시지 수정"
              : `${replyTo?.sender_name}에게 답장: ${replyTo?.body || (replyTo?.attachment ? `📎 ${replyTo.attachment.file_name}` : "")}`}
          </span>
          <button type="button" aria-label="취소" onClick={cancelMode} className="rounded p-1 hover:bg-violet-100 dark:hover:bg-violet-900">
            <X aria-hidden="true" className="size-4" />
          </button>
        </div>
      )}
      {attachment && !editing && (
        <div className="mb-1.5 flex items-center gap-2 rounded-xl border border-violet-100 bg-violet-50/60 p-1.5 dark:border-violet-900/50 dark:bg-violet-950/30">
          {attachment.preview_url ? (
            <span
              role="img"
              aria-label={`${attachment.file_name} 미리보기`}
              className="size-12 shrink-0 rounded-lg bg-white bg-cover bg-center dark:bg-zinc-900"
              style={{ backgroundImage: `url("${attachment.preview_url}")` }}
            />
          ) : (
            <FileText aria-hidden="true" className="size-9 shrink-0 text-violet-600 dark:text-violet-300" />
          )}
          <span className="min-w-0 flex-1 text-[13px]">
            <span className="block truncate font-semibold">{attachment.file_name}</span>
            <span className="text-muted-foreground">{formatBytes(attachment.size_bytes)} · 보내면 팀원이 내려받을 수 있습니다</span>
          </span>
          <button
            type="button"
            aria-label="첨부 취소"
            onClick={() => useMessengerStore.getState().setAttachment(roomId, null)}
            className="rounded-full p-1 hover:bg-violet-100 dark:hover:bg-violet-900"
          >
            <X aria-hidden="true" className="size-5" />
          </button>
        </div>
      )}
      <div className="flex items-end gap-1.5">
        {!editing && (
          <>
            <input
              ref={fileInput}
              type="file"
              accept={ATTACHMENT_ACCEPT}
              className="hidden"
              tabIndex={-1}
              aria-hidden="true"
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file) void attachFile(roomId, file);
              }}
            />
            <button
              type="button"
              aria-label="파일 첨부 (3MB 이하)"
              title="파일 첨부 · 스크린샷은 Ctrl+V"
              onClick={() => fileInput.current?.click()}
              className="inline-flex size-10 shrink-0 items-center justify-center rounded-full text-violet-700 hover:bg-violet-50 dark:text-violet-200 dark:hover:bg-violet-950/50"
            >
              <Paperclip aria-hidden="true" className="size-5" />
            </button>
          </>
        )}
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
          title="Enter 보내기 · Shift+Enter 줄바꿈 · @ 멘션 · Ctrl+V 스크린샷 · Esc 닫기"
          aria-autocomplete="list"
          onChange={(event) => {
            setText(event.target.value);
            setCaret(event.target.selectionStart);
            setPicked(0);
          }}
          onSelect={(event) => setCaret(event.currentTarget.selectionStart)}
          onKeyDown={onKeyDown}
          onPaste={onPaste}
          className="max-h-40 min-h-10 min-w-0 flex-1 resize-none rounded-2xl border border-violet-200 bg-background px-3.5 py-2 text-[15px] leading-6 outline-none placeholder:text-muted-foreground/70 focus-visible:border-violet-400 focus-visible:ring-2 focus-visible:ring-violet-300/50 dark:border-violet-800/60"
        />
        <button
          type="button"
          onClick={() => void submit()}
          disabled={!canSend || saving}
          aria-label={editing ? "수정 저장" : "보내기"}
          className="inline-flex size-10 shrink-0 items-center justify-center rounded-full bg-[#DBC5FA] text-violet-950 shadow-sm transition-colors hover:bg-[#cdb0f7] disabled:opacity-40"
        >
          <SendHorizontal aria-hidden="true" className="size-5" />
        </button>
      </div>
    </div>
  );
}
