"use client";

import { useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { Check, Copy, FileText, ImageIcon, Paperclip, Send, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { pixelFont } from "@/lib/pixel-font";

// 받는 사람은 화면 표시용입니다. 실제 수신 주소는 백엔드에서 고정합니다.
const RECIPIENT = "ceo.mansu@heymugang.com";
const MAX_FILES = 3;
const MAX_TOTAL_BYTES = 3 * 1024 * 1024;
const MIN_MESSAGE_LENGTH = 5;
const MAX_MESSAGE_LENGTH = 5000;
const ACCEPT =
  ".jpg,.jpeg,.png,.gif,.webp,.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.hwp,.hwpx,.txt,.csv";
const ALLOWED_EXTENSIONS = new Set(ACCEPT.split(","));
const IMAGE_EXTENSIONS = new Set([".jpg", ".jpeg", ".png", ".gif", ".webp"]);

const PIXEL_BOX = "rounded-none border-2 border-foreground/80";
const PIXEL_SHADOW = "shadow-[4px_4px_0_0_oklch(0.7_0.15_295/0.7)]";
const PIXEL_BUTTON = `${PIXEL_BOX} shadow-[3px_3px_0_0_oklch(0.7_0.15_295/0.7)] transition-transform active:translate-x-[2px] active:translate-y-[2px] active:shadow-none`;
const PIXEL_FIELD = `${PIXEL_BOX} bg-background focus-visible:border-violet-500 focus-visible:ring-violet-500/30 dark:bg-input/30`;

// POST /contact 계약: backend/contact/use_cases/dtos/contact_dto.py 와 필드명이 같아야 합니다.
type ContactAttachment = {
  file_name: string;
  content_base64: string;
};

type ContactRequest = {
  reply_to_email: string;
  message: string;
  attachments: ContactAttachment[];
  website: string;
};

type ContactResult = {
  sent: boolean;
};

type Status = { kind: "success" | "error"; text: string } | null;

function extensionOf(name: string) {
  const dot = name.lastIndexOf(".");
  return dot < 0 ? "" : name.slice(dot).toLowerCase();
}

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes}B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)}KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)}MB`;
}

function readBase64(file: File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = typeof reader.result === "string" ? reader.result : "";
      resolve(result.slice(result.indexOf(",") + 1));
    };
    reader.onerror = () => reject(new Error(`${file.name} 파일을 읽을 수 없습니다.`));
    reader.readAsDataURL(file);
  });
}

type ContactMailDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
};

export function ContactMailDialog({ open, onOpenChange }: ContactMailDialogProps) {
  const [replyTo, setReplyTo] = useState("");
  const [message, setMessage] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [website, setWebsite] = useState("");
  const [sending, setSending] = useState(false);
  const [copied, setCopied] = useState(false);
  const [status, setStatus] = useState<Status>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const totalBytes = files.reduce((sum, file) => sum + file.size, 0);

  function handleOpenChange(next: boolean) {
    if (sending) return;
    if (!next) {
      setStatus(null);
      setCopied(false);
    }
    onOpenChange(next);
  }

  async function copyRecipient() {
    try {
      await navigator.clipboard.writeText(RECIPIENT);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setStatus({ kind: "error", text: "주소를 복사하지 못했습니다. 직접 선택해 복사해 주세요." });
    }
  }

  function handleFiles(event: ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (picked.length === 0) return;

    const invalid = picked.find((file) => !ALLOWED_EXTENSIONS.has(extensionOf(file.name)));
    if (invalid) {
      setStatus({ kind: "error", text: `${invalid.name}: 이미지 또는 문서 파일만 첨부할 수 있습니다.` });
      return;
    }
    const next = [...files, ...picked];
    if (next.length > MAX_FILES) {
      setStatus({ kind: "error", text: `첨부파일은 최대 ${MAX_FILES}개까지 가능합니다.` });
      return;
    }
    if (next.reduce((sum, file) => sum + file.size, 0) > MAX_TOTAL_BYTES) {
      setStatus({ kind: "error", text: "첨부파일은 합계 3MB 이하만 보낼 수 있습니다." });
      return;
    }
    setStatus(null);
    setFiles(next);
  }

  function removeFile(index: number) {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sending) return;
    if (message.trim().length < MIN_MESSAGE_LENGTH) {
      setStatus({ kind: "error", text: `메일 내용을 ${MIN_MESSAGE_LENGTH}자 이상 입력해 주세요.` });
      return;
    }

    setSending(true);
    setStatus(null);
    try {
      const attachments = await Promise.all(
        files.map(async (file) => ({ file_name: file.name, content_base64: await readBase64(file) })),
      );
      const body: ContactRequest = {
        reply_to_email: replyTo.trim(),
        message,
        attachments,
        website,
      };
      await api<ContactResult>("/contact", body);
      setMessage("");
      setFiles([]);
      setStatus({ kind: "success", text: "문의 메일을 보냈습니다. 입력하신 주소로 회신드릴게요!" });
    } catch (error) {
      setStatus({
        kind: "error",
        text: error instanceof Error ? error.message : "메일을 보내지 못했습니다.",
      });
    } finally {
      setSending(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent
        className={`max-h-[92dvh] max-w-[calc(100%-1.5rem)] gap-5 overflow-y-auto bg-card p-5 sm:max-w-lg sm:p-6 ${PIXEL_BOX} ${PIXEL_SHADOW}`}
      >
        <DialogHeader className="text-left">
          <span className={`${pixelFont.className} text-[10px] tracking-tight text-violet-600 dark:text-violet-300`}>
            CONTACT MAIL
          </span>
          <DialogTitle className="text-xl">헤이무강에 메일 보내기</DialogTitle>
          <DialogDescription>
            협업 제안, 문의, 피드백 모두 환영해요. 남겨 주신 주소로 답장드립니다.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="relative grid gap-4">
          <div className="grid gap-1.5">
            <Label htmlFor="contact-recipient">받는 사람</Label>
            <div className="flex gap-2">
              <Input
                id="contact-recipient"
                value={RECIPIENT}
                readOnly
                className={`h-9 flex-1 bg-muted font-mono text-sm ${PIXEL_FIELD}`}
              />
              <Button
                type="button"
                variant="outline"
                onClick={() => void copyRecipient()}
                aria-label="받는 사람 이메일 주소 복사"
                className={`h-9 shrink-0 ${PIXEL_BUTTON}`}
              >
                {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}
                <span className="hidden sm:inline">{copied ? "복사됨" : "복사"}</span>
              </Button>
            </div>
            <p aria-live="polite" className="sr-only">
              {copied ? "이메일 주소를 복사했습니다." : ""}
            </p>
          </div>

          <div className="grid gap-1.5">
            <Label htmlFor="contact-reply-to">회신받을 이메일</Label>
            <Input
              id="contact-reply-to"
              type="email"
              required
              autoComplete="email"
              inputMode="email"
              maxLength={254}
              placeholder="you@example.com"
              value={replyTo}
              onChange={(event) => setReplyTo(event.target.value)}
              className={`h-9 ${PIXEL_FIELD}`}
            />
          </div>

          <div className="grid gap-1.5">
            <div className="flex items-baseline justify-between">
              <Label htmlFor="contact-message">메일 내용</Label>
              <span className="text-xs text-muted-foreground tabular-nums">
                {message.length.toLocaleString()} / {MAX_MESSAGE_LENGTH.toLocaleString()}
              </span>
            </div>
            <Textarea
              id="contact-message"
              required
              minLength={MIN_MESSAGE_LENGTH}
              maxLength={MAX_MESSAGE_LENGTH}
              placeholder="문의하실 내용을 적어 주세요."
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              className={`field-sizing-fixed min-h-36 resize-y ${PIXEL_FIELD}`}
            />
          </div>

          {/* 스팸 방지용 숨김 입력란: 사람에게는 보이지 않고 자동 입력 봇만 채웁니다. */}
          <div aria-hidden="true" className="absolute -left-[9999px] h-px w-px overflow-hidden">
            <label htmlFor="contact-website">웹사이트</label>
            <input
              id="contact-website"
              type="text"
              tabIndex={-1}
              autoComplete="off"
              value={website}
              onChange={(event) => setWebsite(event.target.value)}
            />
          </div>

          <div className="grid gap-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={files.length >= MAX_FILES || sending}
                onClick={() => fileInputRef.current?.click()}
                className={PIXEL_BUTTON}
              >
                <Paperclip aria-hidden="true" />
                파일 첨부
              </Button>
              <span className="text-xs text-muted-foreground tabular-nums">
                {files.length}/{MAX_FILES}개 · {formatBytes(totalBytes)} / 3MB
              </span>
            </div>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept={ACCEPT}
              onChange={handleFiles}
              className="hidden"
              aria-label="첨부파일 선택"
            />
            <p className="text-xs text-muted-foreground">
              이미지(JPG·PNG·GIF·WEBP), 문서(PDF·DOC·XLS·PPT·HWP·TXT·CSV) · 최대 3개, 합계 3MB
            </p>
            {files.length > 0 && (
              <ul className="grid gap-1.5">
                {files.map((file, index) => (
                  <li
                    key={`${file.name}-${index}`}
                    className="flex items-center gap-2 border-2 border-dashed border-foreground/40 px-2.5 py-1.5 text-sm"
                  >
                    {IMAGE_EXTENSIONS.has(extensionOf(file.name)) ? (
                      <ImageIcon className="size-4 shrink-0 text-violet-500" aria-hidden="true" />
                    ) : (
                      <FileText className="size-4 shrink-0 text-violet-500" aria-hidden="true" />
                    )}
                    <span className="min-w-0 flex-1 truncate">{file.name}</span>
                    <span className="shrink-0 text-xs text-muted-foreground tabular-nums">
                      {formatBytes(file.size)}
                    </span>
                    <button
                      type="button"
                      onClick={() => removeFile(index)}
                      disabled={sending}
                      aria-label={`${file.name} 첨부 취소`}
                      className="flex size-6 shrink-0 items-center justify-center text-muted-foreground hover:bg-muted hover:text-foreground"
                    >
                      <X className="size-4" aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {status && (
            <p
              role={status.kind === "error" ? "alert" : "status"}
              className={`border-2 px-3 py-2 text-sm ${
                status.kind === "success"
                  ? "border-violet-500 bg-violet-500/10 text-violet-700 dark:text-violet-200"
                  : "border-destructive bg-destructive/10 text-destructive"
              }`}
            >
              {status.text}
            </p>
          )}

          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="outline"
              disabled={sending}
              onClick={() => handleOpenChange(false)}
              className={PIXEL_BUTTON}
            >
              닫기
            </Button>
            <Button
              type="submit"
              disabled={sending}
              className={`bg-violet-600 text-white hover:bg-violet-500 dark:bg-violet-500 dark:hover:bg-violet-400 ${PIXEL_BUTTON}`}
            >
              <Send aria-hidden="true" />
              {sending ? "보내는 중…" : "보내기"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
