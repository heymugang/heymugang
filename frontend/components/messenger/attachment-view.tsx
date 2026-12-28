"use client";

import { useEffect, useState } from "react";
import { Download, FileArchive, FileSpreadsheet, FileText, ImageOff, Loader2, ZoomIn, ZoomOut } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { attachmentUrl, handleMessengerError } from "@/lib/messenger-actions";
import { saveUrl } from "@/lib/messenger-files";
import { formatBytes } from "@/lib/messenger-format";
import type { MessengerAttachment } from "@/lib/messenger-types";

type Loaded = { id: string; url: string } | { id: string; failed: true };

/** 첨부 이미지 Blob URL(같은 첨부는 한 번만 받음). 화면에 보일 때만 받습니다. */
function useAttachmentUrl(attachmentId: string, enabled: boolean): { url: string | null; failed: boolean } {
  const [loaded, setLoaded] = useState<Loaded | null>(null);

  useEffect(() => {
    if (!enabled) return;
    let alive = true;
    attachmentUrl(attachmentId)
      .then((file) => alive && setLoaded({ id: attachmentId, url: file.url }))
      .catch(() => alive && setLoaded({ id: attachmentId, failed: true }));
    return () => {
      alive = false;
    };
  }, [attachmentId, enabled]);

  if (!loaded || loaded.id !== attachmentId) return { url: null, failed: false };
  return "url" in loaded ? { url: loaded.url, failed: false } : { url: null, failed: true };
}

async function download(attachment: MessengerAttachment): Promise<void> {
  try {
    const file = await attachmentUrl(attachment.attachment_id);
    saveUrl(file.url, attachment.file_name);
  } catch (err) {
    handleMessengerError(err, "첨부파일을 내려받지 못했습니다.");
  }
}

function FileIcon({ contentType }: { contentType: string }) {
  const className = "size-8 shrink-0 text-violet-600 dark:text-violet-300";
  if (contentType.includes("spreadsheet") || contentType === "text/csv") {
    return <FileSpreadsheet aria-hidden="true" className={className} />;
  }
  if (contentType === "application/zip") return <FileArchive aria-hidden="true" className={className} />;
  return <FileText aria-hidden="true" className={className} />;
}

export function AttachmentView({ attachment, mine }: { attachment: MessengerAttachment; mine: boolean }) {
  return attachment.kind === "image" ? (
    <ImageAttachment attachment={attachment} />
  ) : (
    <FileAttachment attachment={attachment} mine={mine} />
  );
}

function ImageAttachment({ attachment }: { attachment: MessengerAttachment }) {
  const [node, setNode] = useState<HTMLButtonElement | null>(null);
  const [seen, setSeen] = useState(false);
  const [open, setOpen] = useState(false);
  const [zoom, setZoom] = useState(false);
  const { url, failed } = useAttachmentUrl(attachment.attachment_id, seen);

  // 긴 대화에서 모든 이미지를 한꺼번에 받지 않도록, 화면에 들어올 때 받습니다.
  useEffect(() => {
    if (!node || seen) return;
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) setSeen(true);
    }, { rootMargin: "200px" });
    observer.observe(node);
    return () => observer.disconnect();
  }, [node, seen]);

  return (
    <>
      <button
        ref={setNode}
        type="button"
        onClick={() => url && setOpen(true)}
        aria-label={`${attachment.file_name} 크게 보기`}
        className="mb-1 block overflow-hidden rounded-xl bg-black/5 outline-none focus-visible:ring-2 focus-visible:ring-violet-400 dark:bg-white/10"
      >
        {url ? (
          // 백엔드에서 받은 비공개 첨부(메모리의 Blob URL)라 next/image 대신 배경 이미지로 보여 줍니다.
          <span
            role="img"
            aria-label={attachment.file_name}
            className="block h-44 w-56 max-w-full bg-contain bg-center bg-no-repeat"
            style={{ backgroundImage: `url("${url}")` }}
          />
        ) : (
          <span className="flex h-32 w-48 max-w-full items-center justify-center text-[13px] text-muted-foreground">
            {failed ? (
              <span className="flex items-center gap-1">
                <ImageOff aria-hidden="true" className="size-5" /> 이미지를 불러오지 못했습니다
              </span>
            ) : (
              <Loader2 aria-hidden="true" className="size-5 animate-spin" />
            )}
          </span>
        )}
      </button>
      <Dialog open={open} onOpenChange={(next) => { setOpen(next); if (!next) setZoom(false); }}>
        <DialogContent className="max-h-[calc(100dvh-2rem)] gap-3 sm:max-w-3xl">
          <DialogTitle className="truncate pr-8 text-base">{attachment.file_name}</DialogTitle>
          <DialogDescription className="sr-only">첨부 이미지 크게 보기</DialogDescription>
          <div className={`max-h-[70dvh] overflow-auto rounded-lg bg-muted ${zoom ? "cursor-zoom-out" : "cursor-zoom-in"}`}>
            {url && (
              <button
                type="button"
                aria-label={zoom ? "맞춰 보기" : "확대"}
                onClick={() => setZoom((value) => !value)}
                className={`block bg-center bg-no-repeat bg-contain outline-none ${zoom ? "h-[160dvh] w-[200%]" : "h-[60dvh] w-full"}`}
                style={{ backgroundImage: `url("${url}")` }}
              />
            )}
          </div>
          <div className="flex items-center justify-between gap-2 text-[13px] text-muted-foreground">
            <span>{formatBytes(attachment.size_bytes)}</span>
            <span className="flex gap-2">
              <button
                type="button"
                onClick={() => setZoom((value) => !value)}
                className="inline-flex items-center gap-1 rounded-full border px-3 py-1.5 text-foreground hover:bg-muted"
              >
                {zoom ? <ZoomOut aria-hidden="true" className="size-4" /> : <ZoomIn aria-hidden="true" className="size-4" />}
                {zoom ? "맞춰 보기" : "확대"}
              </button>
              <button
                type="button"
                onClick={() => void download(attachment)}
                className="inline-flex items-center gap-1 rounded-full bg-[#DBC5FA] px-3 py-1.5 font-medium text-violet-950 hover:bg-[#cdb0f7]"
              >
                <Download aria-hidden="true" className="size-4" />
                다운로드
              </button>
            </span>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}

function FileAttachment({ attachment, mine }: { attachment: MessengerAttachment; mine: boolean }) {
  const [busy, setBusy] = useState(false);
  return (
    <button
      type="button"
      disabled={busy}
      onClick={async () => {
        setBusy(true);
        await download(attachment);
        setBusy(false);
      }}
      aria-label={`${attachment.file_name} 내려받기 (${formatBytes(attachment.size_bytes)})`}
      className={`mb-1 flex w-56 max-w-full items-center gap-2 rounded-xl px-2.5 py-2 text-left outline-none focus-visible:ring-2 focus-visible:ring-violet-400 ${
        mine ? "bg-white/50 hover:bg-white/70" : "bg-background/70 hover:bg-background dark:bg-black/20"
      }`}
    >
      <FileIcon contentType={attachment.content_type} />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-semibold">{attachment.file_name}</span>
        <span className="block text-xs opacity-70">{formatBytes(attachment.size_bytes)}</span>
      </span>
      {busy ? (
        <Loader2 aria-hidden="true" className="size-5 shrink-0 animate-spin" />
      ) : (
        <Download aria-hidden="true" className="size-5 shrink-0 opacity-70" />
      )}
    </button>
  );
}
