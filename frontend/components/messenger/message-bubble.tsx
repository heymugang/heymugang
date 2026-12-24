"use client";

import { useRef, useState, type PointerEvent } from "react";
import { Copy, CornerUpLeft, Pencil, RotateCw, Trash2, X } from "lucide-react";
import { MemberAvatar } from "@/components/messenger/member-avatar";
import { deleteMessage, retrySend, toggleReaction } from "@/lib/messenger-actions";
import { formatTime } from "@/lib/messenger-format";
import { REACTION_EMOJI, REACTIONS, type MessengerMessage, type MessengerReply } from "@/lib/messenger-types";
import type { PendingMessage } from "@/store/messenger-store";
import { useMessengerStore } from "@/store/messenger-store";

const LONG_PRESS_MS = 450;

function ReplyQuote({ reply, mine }: { reply: MessengerReply; mine: boolean }) {
  return (
    <span
      className={`mb-1 block rounded-lg border-l-2 px-2 py-1 text-xs ${
        mine
          ? "border-violet-500/70 bg-white/45 text-violet-950/80"
          : "border-violet-400/70 bg-black/5 text-foreground/75 dark:bg-white/10"
      }`}
    >
      {reply.visible ? (
        <>
          <span className="block font-semibold">{reply.sender_name}</span>
          <span className="line-clamp-2 break-words">{reply.deleted ? "삭제된 메시지입니다." : reply.preview}</span>
        </>
      ) : (
        <span>이전 대화에 대한 답장</span>
      )}
    </span>
  );
}

/** 보내는 중·실패한 내 메시지 */
export function PendingBubble({ pending }: { pending: PendingMessage }) {
  return (
    <div className="flex justify-end px-3 py-0.5">
      <div className="flex max-w-[78%] items-end gap-1.5">
        <span className="pb-0.5 text-[10px] text-muted-foreground">
          {pending.failed ? (
            <span className="flex items-center gap-1 text-rose-500">
              <button
                type="button"
                onClick={() => retrySend(pending.room_id, pending.client_message_id)}
                className="inline-flex items-center gap-0.5 rounded px-1 hover:bg-rose-50 dark:hover:bg-rose-950/40"
              >
                <RotateCw aria-hidden="true" className="size-3" />
                다시 보내기
              </button>
              <button
                type="button"
                aria-label="보내지 않고 지우기"
                onClick={() => useMessengerStore.getState().dropPending(pending.room_id, pending.client_message_id)}
                className="rounded p-0.5 hover:bg-rose-50 dark:hover:bg-rose-950/40"
              >
                <X aria-hidden="true" className="size-3" />
              </button>
            </span>
          ) : (
            "보내는 중"
          )}
        </span>
        <div className="rounded-2xl rounded-br-md bg-[#DBC5FA]/70 px-3 py-2 text-sm whitespace-pre-wrap break-words text-violet-950 shadow-sm">
          {pending.reply_to && <ReplyQuote reply={pending.reply_to} mine />}
          {pending.body}
        </div>
      </div>
    </div>
  );
}

export function MessageBubble({
  message,
  showSender,
  unread,
  menuOpen,
  onMenu,
  onEdit,
}: {
  message: MessengerMessage;
  showSender: boolean;
  /** 이 메시지를 아직 읽지 않은 참여자 수 */
  unread: number;
  menuOpen: boolean;
  onMenu: (open: boolean) => void;
  onEdit: (message: MessengerMessage) => void;
}) {
  const mine = message.mine;
  const press = useRef<number | undefined>(undefined);
  const [confirmDelete, setConfirmDelete] = useState(false);

  function startPress(event: PointerEvent) {
    if (event.pointerType !== "touch" || message.deleted) return;
    press.current = window.setTimeout(() => onMenu(true), LONG_PRESS_MS);
  }

  function cancelPress() {
    window.clearTimeout(press.current);
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(message.body);
      useMessengerStore.getState().setNotice("메시지를 복사했습니다.");
    } catch {
      useMessengerStore.getState().setNotice("복사하지 못했습니다.");
    }
    onMenu(false);
  }

  const actionButton =
    "inline-flex size-7 items-center justify-center rounded-full text-foreground/70 outline-none hover:bg-violet-100 hover:text-violet-900 focus-visible:ring-2 focus-visible:ring-violet-400 dark:hover:bg-violet-900/50 dark:hover:text-violet-100";

  const toolbar = !message.deleted && (
    <div
      role="toolbar"
      aria-label="메시지 동작"
      className={`absolute -top-9 z-10 items-center gap-0.5 rounded-full border border-violet-100 bg-background/95 px-1 py-0.5 shadow-md backdrop-blur dark:border-violet-900/50 ${
        mine ? "right-0" : "left-0"
      } ${menuOpen ? "flex" : "hidden group-hover/message:flex group-focus-within/message:flex"}`}
    >
      {REACTIONS.map((reaction) => (
        <button
          key={reaction}
          type="button"
          className={`${actionButton} text-base`}
          aria-label={`${REACTION_EMOJI[reaction]} 반응`}
          onClick={() => {
            void toggleReaction(message, reaction);
            onMenu(false);
          }}
        >
          {REACTION_EMOJI[reaction]}
        </button>
      ))}
      <span aria-hidden="true" className="mx-0.5 h-4 w-px bg-border" />
      <button
        type="button"
        className={actionButton}
        aria-label="답장"
        onClick={() => {
          useMessengerStore.getState().setReplyTo(message.room_id, message);
          onMenu(false);
        }}
      >
        <CornerUpLeft className="size-3.5" />
      </button>
      <button type="button" className={actionButton} aria-label="복사" onClick={() => void copy()}>
        <Copy className="size-3.5" />
      </button>
      {mine && (
        <>
          <button
            type="button"
            className={actionButton}
            aria-label="수정"
            onClick={() => {
              onEdit(message);
              onMenu(false);
            }}
          >
            <Pencil className="size-3.5" />
          </button>
          <button type="button" className={actionButton} aria-label="삭제" onClick={() => setConfirmDelete(true)}>
            <Trash2 className="size-3.5" />
          </button>
        </>
      )}
    </div>
  );

  return (
    <div className={`flex gap-2 px-3 ${showSender ? "pt-2.5" : "pt-0.5"} ${mine ? "justify-end" : "justify-start"}`}>
      {!mine && (
        <span className="w-8 shrink-0">
          {showSender && <MemberAvatar character={message.sender_character_key} name={message.sender_name} size="sm" />}
        </span>
      )}
      <div className={`flex max-w-[78%] min-w-0 flex-col ${mine ? "items-end" : "items-start"}`}>
        {!mine && showSender && <span className="mb-0.5 ml-1 text-xs font-medium text-foreground/70">{message.sender_name}</span>}
        <div className={`flex items-end gap-1.5 ${mine ? "flex-row-reverse" : ""}`}>
          <div
            className="group/message relative"
            onPointerDown={startPress}
            onPointerUp={cancelPress}
            onPointerLeave={cancelPress}
            onPointerCancel={cancelPress}
            onContextMenu={(event) => {
              if (menuOpen) event.preventDefault();
            }}
          >
            {toolbar}
            <div
              tabIndex={0}
              className={`rounded-2xl px-3 py-2 text-sm whitespace-pre-wrap break-words shadow-sm outline-none select-text focus-visible:ring-2 focus-visible:ring-violet-400 ${
                mine
                  ? "rounded-br-md bg-[#DBC5FA] text-violet-950"
                  : "rounded-bl-md bg-zinc-100 text-zinc-900 dark:bg-zinc-800 dark:text-zinc-100"
              } ${message.deleted ? "italic opacity-70" : ""}`}
            >
              {message.reply_to && !message.deleted && <ReplyQuote reply={message.reply_to} mine={mine} />}
              {message.deleted ? "삭제된 메시지입니다." : message.body}
            </div>
            {confirmDelete && (
              <div className={`absolute top-full z-10 mt-1 flex items-center gap-1 rounded-lg border bg-background p-1 text-xs shadow-md ${mine ? "right-0" : "left-0"}`}>
                <span className="px-1">삭제할까요?</span>
                <button
                  type="button"
                  className="rounded bg-rose-500 px-2 py-0.5 font-medium text-white hover:bg-rose-600"
                  onClick={() => {
                    setConfirmDelete(false);
                    onMenu(false);
                    void deleteMessage(message);
                  }}
                >
                  삭제
                </button>
                <button type="button" className="rounded px-2 py-0.5 hover:bg-muted" onClick={() => setConfirmDelete(false)}>
                  취소
                </button>
              </div>
            )}
          </div>
          <span className={`flex shrink-0 flex-col pb-0.5 text-[10px] leading-tight text-muted-foreground ${mine ? "items-end" : "items-start"}`}>
            {unread > 0 ? (
              <span className="font-semibold text-violet-600 dark:text-violet-300" aria-label={`${unread}명 읽지 않음`}>
                {unread}
              </span>
            ) : (
              mine && <span>읽음</span>
            )}
            {message.edited_at && !message.deleted && <span>수정됨</span>}
            <time dateTime={message.created_at}>{formatTime(message.created_at)}</time>
          </span>
        </div>
        {message.reactions.length > 0 && (
          <div className={`mt-1 flex flex-wrap gap-1 ${mine ? "justify-end" : "justify-start"}`}>
            {message.reactions.map((reaction) => (
              <button
                key={reaction.reaction}
                type="button"
                title={reaction.member_names.join(", ")}
                aria-label={`${REACTION_EMOJI[reaction.reaction]} ${reaction.count}명: ${reaction.member_names.join(", ")}${
                  reaction.reacted_by_me ? " (누르면 취소)" : ""
                }`}
                aria-pressed={reaction.reacted_by_me}
                onClick={() => void toggleReaction(message, reaction.reaction)}
                className={`inline-flex items-center gap-1 rounded-full border px-1.5 py-0.5 text-xs shadow-sm ${
                  reaction.reacted_by_me
                    ? "border-violet-300 bg-violet-100 text-violet-900 dark:border-violet-700 dark:bg-violet-900/50 dark:text-violet-100"
                    : "border-border bg-background text-foreground/80 hover:bg-muted"
                }`}
              >
                <span>{REACTION_EMOJI[reaction.reaction]}</span>
                <span className="font-medium">{reaction.count}</span>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
