"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Download,
  Inbox,
  Mail,
  MailOpen,
  Paperclip,
  RefreshCw,
  Reply,
  Search,
} from "lucide-react";
import { PixelSprite } from "@/components/pixel-sprite";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";
import type {
  MailboxAttachmentFile,
  MailboxList,
  MailboxListItem,
  MailboxMessage,
  MailboxReadRequest,
  MailboxReadResult,
} from "@/lib/office-types";

const MAILBOX_ADDRESS = "ceo.mansu@heymugang.com";
const REPLY_QUOTE_LIMIT = 1500;

const dateTimeFormat = new Intl.DateTimeFormat("ko-KR", {
  timeZone: "Asia/Seoul",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

const shortFormat = new Intl.DateTimeFormat("ko-KR", {
  timeZone: "Asia/Seoul",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes}B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)}KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)}MB`;
}

function gmailReplyUrl(message: MailboxMessage) {
  const quoted = message.message.slice(0, REPLY_QUOTE_LIMIT);
  const body = [
    "",
    "",
    `---- ${dateTimeFormat.format(new Date(message.received_at))} 헤이무강 홈페이지 문의 원문 ----`,
    ...quoted.split("\n").map((line) => `> ${line}`),
    message.message.length > REPLY_QUOTE_LIMIT ? "> …" : "",
  ].join("\n");
  const params = new URLSearchParams({
    view: "cm",
    fs: "1",
    to: message.sender_email,
    su: `Re: ${message.subject}`,
    body,
  });
  return `https://mail.google.com/mail/?${params.toString()}`;
}

function saveBase64File(file: MailboxAttachmentFile) {
  const binary = atob(file.content_base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  const url = URL.createObjectURL(new Blob([bytes], { type: file.content_type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = file.file_name;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function errorMessage(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback;
}

type OfficeMailboxProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onUnreadCountChange: (count: number) => void;
  onUnauthorized: () => void;
};

export function OfficeMailbox({ open, onOpenChange, onUnreadCountChange, onUnauthorized }: OfficeMailboxProps) {
  const [items, setItems] = useState<MailboxListItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [listLoading, setListLoading] = useState(false);
  const [listError, setListError] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<MailboxMessage | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);

  const handleError = useCallback(
    (error: unknown) => {
      if (error instanceof ApiError && error.status === 401) onUnauthorized();
    },
    [onUnauthorized],
  );

  useEffect(() => {
    if (!open) return;
    let active = true;

    async function loadList() {
      setListLoading(true);
      setListError("");
      try {
        const path = query ? `/admin/mailbox?query=${encodeURIComponent(query)}` : "/admin/mailbox";
        const data = await api<MailboxList>(path);
        if (!active) return;
        setItems(data.items);
        setUnreadCount(data.unread_count);
        onUnreadCountChange(data.unread_count);
      } catch (error) {
        if (!active) return;
        handleError(error);
        setListError(errorMessage(error, "우편함을 불러오지 못했습니다."));
      } finally {
        if (active) setListLoading(false);
      }
    }

    void loadList();
    return () => {
      active = false;
    };
  }, [open, query, reloadToken, onUnreadCountChange, handleError]);

  function applyReadResult(result: MailboxReadResult) {
    setItems((prev) => prev.map((item) => (item.id === result.id ? { ...item, is_read: result.is_read } : item)));
    setSelected((prev) => (prev && prev.id === result.id ? { ...prev, is_read: result.is_read } : prev));
    setUnreadCount(result.unread_count);
    onUnreadCountChange(result.unread_count);
  }

  async function setRead(messageId: string, isRead: boolean) {
    const body: MailboxReadRequest = { is_read: isRead };
    const result = await api<MailboxReadResult>(`/admin/mailbox/${messageId}/read`, body);
    applyReadResult(result);
  }

  async function openMessage(item: MailboxListItem) {
    setSelectedId(item.id);
    setSelected(null);
    setDetailError("");
    setDetailLoading(true);
    try {
      const detail = await api<MailboxMessage>(`/admin/mailbox/${item.id}`);
      setSelected(detail);
      if (!detail.is_read) await setRead(detail.id, true);
    } catch (error) {
      handleError(error);
      setDetailError(errorMessage(error, "문의를 불러오지 못했습니다."));
    } finally {
      setDetailLoading(false);
    }
  }

  async function toggleRead() {
    if (!selected) return;
    setDetailError("");
    try {
      await setRead(selected.id, !selected.is_read);
    } catch (error) {
      handleError(error);
      setDetailError(errorMessage(error, "읽음 상태를 바꾸지 못했습니다."));
    }
  }

  async function downloadAttachment(attachmentId: string) {
    if (!selected || downloadingId) return;
    setDownloadingId(attachmentId);
    setDetailError("");
    try {
      const file = await api<MailboxAttachmentFile>(`/admin/mailbox/${selected.id}/attachments/${attachmentId}`);
      saveBase64File(file);
    } catch (error) {
      handleError(error);
      setDetailError(errorMessage(error, "첨부파일을 내려받지 못했습니다."));
    } finally {
      setDownloadingId(null);
    }
  }

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setQuery(searchInput.trim());
    setReloadToken((token) => token + 1);
  }

  function refresh() {
    setReloadToken((token) => token + 1);
  }

  function closeDetail() {
    setSelectedId(null);
    setSelected(null);
    setDetailError("");
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="flex h-[min(88dvh,46rem)] max-w-[calc(100%-1.5rem)] flex-col gap-0 overflow-hidden rounded-xl border-2 border-violet-500/50 p-0 shadow-[4px_4px_0_0_oklch(0.7_0.15_295/0.7)] sm:max-w-5xl">
        <DialogHeader className="flex-row items-center gap-3 border-b px-4 py-3 pr-12 text-left sm:px-5">
          <span
            aria-hidden="true"
            className="flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-gradient-to-b from-[#2a2046] to-[#3a2a52]"
          >
            <PixelSprite agent="ceo_mansu" className="size-10 translate-y-1" />
          </span>
          <div className="min-w-0 flex-1">
            <DialogTitle className="flex flex-wrap items-center gap-2 text-lg">
              CEO 만수의 우편함
              <span
                className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                  unreadCount > 0 ? "bg-red-500 text-white" : "bg-muted text-muted-foreground"
                }`}
              >
                읽지 않음 {unreadCount}
              </span>
            </DialogTitle>
            <DialogDescription className="truncate">
              {MAILBOX_ADDRESS} · 홈페이지 문의 팝업으로 접수된 메일만 표시합니다.
            </DialogDescription>
          </div>
        </DialogHeader>

        <div className="flex min-h-0 flex-1">
          {/* 목록 */}
          <section
            aria-label="받은 문의 목록"
            className={`min-h-0 w-full flex-col border-r md:flex md:w-[22rem] md:shrink-0 ${selectedId ? "hidden" : "flex"}`}
          >
            <div className="flex gap-2 border-b p-3">
              <form onSubmit={handleSearch} role="search" className="flex flex-1 gap-2">
                <label htmlFor="mailbox-search" className="sr-only">
                  보낸 사람, 제목, 본문 검색
                </label>
                <Input
                  id="mailbox-search"
                  value={searchInput}
                  maxLength={100}
                  onChange={(event) => setSearchInput(event.target.value)}
                  placeholder="보낸 사람·제목·본문 검색"
                  className="h-9"
                />
                <Button type="submit" variant="outline" size="icon" aria-label="검색" className="size-9 shrink-0">
                  <Search aria-hidden="true" />
                </Button>
              </form>
              <Button
                type="button"
                variant="outline"
                size="icon"
                aria-label="새로고침"
                title="새로고침"
                onClick={refresh}
                disabled={listLoading}
                className="size-9 shrink-0"
              >
                <RefreshCw className={listLoading ? "motion-safe:animate-spin" : undefined} aria-hidden="true" />
              </Button>
            </div>

            {query && (
              <p className="flex items-center justify-between border-b px-3 py-1.5 text-xs text-muted-foreground">
                “{query}” 검색 결과 {items.length}건
                <button
                  type="button"
                  className="underline underline-offset-2"
                  onClick={() => {
                    setSearchInput("");
                    setQuery("");
                  }}
                >
                  검색 해제
                </button>
              </p>
            )}

            <div className="min-h-0 flex-1 overflow-y-auto">
              {listError ? (
                <p role="alert" className="m-3 flex gap-2 rounded-lg border border-destructive/40 bg-destructive/5 p-3 text-sm text-destructive">
                  <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                  {listError}
                </p>
              ) : listLoading && items.length === 0 ? (
                <p role="status" className="p-6 text-center text-sm text-muted-foreground">
                  우편함을 불러오는 중…
                </p>
              ) : items.length === 0 ? (
                <div className="flex flex-col items-center gap-2 p-10 text-center text-sm text-muted-foreground">
                  <Inbox className="size-8" aria-hidden="true" />
                  {query ? "검색 결과가 없습니다." : "아직 받은 문의가 없습니다."}
                </div>
              ) : (
                <ul>
                  {items.map((item) => (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => void openMessage(item)}
                        aria-current={selectedId === item.id ? "true" : undefined}
                        className="flex w-full gap-2.5 border-b px-3 py-3 text-left transition-colors hover:bg-muted aria-[current=true]:bg-violet-500/10"
                      >
                        <span className="mt-1.5 flex size-2 shrink-0">
                          {!item.is_read && <span className="size-2 rounded-full bg-violet-500" aria-label="읽지 않음" />}
                        </span>
                        <span className="grid min-w-0 flex-1 gap-0.5">
                          <span className="flex items-baseline justify-between gap-2">
                            <span className={`truncate text-sm ${item.is_read ? "text-muted-foreground" : "font-bold"}`}>
                              {item.sender_email}
                            </span>
                            <time dateTime={item.received_at} className="shrink-0 text-[11px] text-muted-foreground tabular-nums">
                              {shortFormat.format(new Date(item.received_at))}
                            </time>
                          </span>
                          <span className={`truncate text-xs ${item.is_read ? "text-muted-foreground" : "font-semibold"}`}>
                            {item.subject}
                          </span>
                          <span className="line-clamp-2 text-xs text-muted-foreground">{item.preview}</span>
                          <span className="flex gap-2 text-[11px] text-muted-foreground">
                            {item.attachment_count > 0 && (
                              <span className="inline-flex items-center gap-0.5">
                                <Paperclip className="size-3" aria-hidden="true" />
                                첨부 {item.attachment_count}
                              </span>
                            )}
                            {item.delivery_status === "failed" && (
                              <span className="text-destructive">Gmail 전달 실패</span>
                            )}
                          </span>
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>

          {/* 본문 */}
          <section
            aria-label="문의 내용"
            className={`min-h-0 min-w-0 flex-1 flex-col md:flex ${selectedId ? "flex" : "hidden"}`}
          >
            {!selectedId ? (
              <div className="flex flex-1 flex-col items-center justify-center gap-3 p-8 text-center text-sm text-muted-foreground">
                <PixelSprite agent="ceo_mansu" className="size-20" />
                왼쪽 목록에서 문의를 선택하세요.
              </div>
            ) : (
              <>
                <div className="flex items-center gap-2 border-b px-3 py-2 md:hidden">
                  <Button type="button" variant="ghost" size="sm" onClick={closeDetail}>
                    <ArrowLeft aria-hidden="true" />
                    목록
                  </Button>
                </div>
                <div className="min-h-0 flex-1 overflow-y-auto p-4 sm:p-6">
                  {detailError && (
                    <p role="alert" className="mb-4 flex gap-2 rounded-lg border border-destructive/40 bg-destructive/5 p-3 text-sm text-destructive">
                      <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                      {detailError}
                    </p>
                  )}
                  {detailLoading && !selected && (
                    <p role="status" className="text-sm text-muted-foreground">
                      문의를 불러오는 중…
                    </p>
                  )}
                  {selected && (
                    <article className="grid gap-5">
                      <header className="grid gap-2">
                        <h3 className="text-lg font-bold break-words">{selected.subject}</h3>
                        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                          <dt className="text-muted-foreground">보낸 사람</dt>
                          <dd className="break-all">{selected.sender_email}</dd>
                          <dt className="text-muted-foreground">받은 시간</dt>
                          <dd>
                            <time dateTime={selected.received_at}>
                              {dateTimeFormat.format(new Date(selected.received_at))}
                            </time>
                          </dd>
                          <dt className="text-muted-foreground">상태</dt>
                          <dd className="flex flex-wrap gap-1.5">
                            <span className="rounded border px-1.5 text-xs">
                              {selected.is_read ? "읽음" : "읽지 않음"}
                            </span>
                            <span
                              className={`rounded border px-1.5 text-xs ${
                                selected.delivery_status === "failed" ? "border-destructive/50 text-destructive" : ""
                              }`}
                            >
                              {selected.delivery_status === "sent"
                                ? "Gmail 전달 완료"
                                : selected.delivery_status === "failed"
                                  ? "Gmail 전달 실패"
                                  : "전달 확인 중"}
                            </span>
                          </dd>
                        </dl>
                        <div className="flex flex-wrap gap-2 pt-1">
                          <Button asChild size="sm" className="bg-violet-600 text-white hover:bg-violet-500">
                            <a href={gmailReplyUrl(selected)} target="_blank" rel="noopener noreferrer">
                              <Reply aria-hidden="true" />
                              Gmail로 회신하기
                            </a>
                          </Button>
                          <Button type="button" size="sm" variant="outline" onClick={() => void toggleRead()}>
                            {selected.is_read ? <Mail aria-hidden="true" /> : <MailOpen aria-hidden="true" />}
                            {selected.is_read ? "읽지 않음으로 표시" : "읽음으로 표시"}
                          </Button>
                        </div>
                      </header>

                      <div className="rounded-lg border bg-muted/30 p-4 text-sm leading-relaxed break-words whitespace-pre-wrap">
                        {selected.message}
                      </div>

                      <section className="grid gap-2">
                        <h4 className="text-xs font-semibold text-muted-foreground">
                          첨부파일 {selected.attachments.length}개
                        </h4>
                        {selected.attachments.length === 0 ? (
                          <p className="text-sm text-muted-foreground">첨부파일이 없습니다.</p>
                        ) : (
                          <ul className="grid gap-1.5">
                            {selected.attachments.map((attachment) => (
                              <li
                                key={attachment.id}
                                className="flex items-center gap-2 rounded-lg border px-3 py-2 text-sm"
                              >
                                <Paperclip className="size-4 shrink-0 text-violet-500" aria-hidden="true" />
                                <span className="min-w-0 flex-1 truncate">{attachment.file_name}</span>
                                <span className="shrink-0 text-xs text-muted-foreground tabular-nums">
                                  {formatBytes(attachment.size_bytes)}
                                </span>
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  disabled={downloadingId !== null}
                                  onClick={() => void downloadAttachment(attachment.id)}
                                  aria-label={`${attachment.file_name} 내려받기`}
                                >
                                  <Download aria-hidden="true" />
                                  <span className="hidden sm:inline">
                                    {downloadingId === attachment.id ? "받는 중…" : "다운로드"}
                                  </span>
                                </Button>
                              </li>
                            ))}
                          </ul>
                        )}
                      </section>
                    </article>
                  )}
                </div>
              </>
            )}
          </section>
        </div>
      </DialogContent>
    </Dialog>
  );
}
