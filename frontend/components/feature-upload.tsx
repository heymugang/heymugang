"use client";

import { useRef, useState, type DragEvent } from "react";
import Link from "next/link";
import { CircleAlert, CircleCheck, FileSpreadsheet, LoaderCircle, Upload, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAuthStore } from "@/store/auth-store";

const ACCEPTED_EXTENSIONS = [".csv", ".xlsx"];
const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

// POST /feature/upload 요청·응답 타입: backend/launcher/feature/model/feature_model.py 와 키가 같아야 합니다.
type FeatureUploadRequest = {
  file_name: string;
  content_base64: string;
};

type FeatureUploadResult = {
  file_name: string;
  size: number;
};

type UploadItem = {
  id: string;
  file: File;
  status: "uploading" | "done" | "error";
  message: string;
};

function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function isAccepted(file: File) {
  const name = file.name.toLowerCase();
  return ACCEPTED_EXTENSIONS.some((extension) => name.endsWith(extension));
}

function readAsBase64(file: File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result);
      resolve(dataUrl.slice(dataUrl.indexOf(",") + 1));
    };
    reader.onerror = () => reject(new Error("파일을 읽을 수 없습니다."));
    reader.readAsDataURL(file);
  });
}

export function FeatureUpload() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [items, setItems] = useState<UploadItem[]>([]);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const user = useAuthStore((state) => state.user);

  function updateItem(id: string, patch: Partial<UploadItem>) {
    setItems((prev) => prev.map((item) => (item.id === id ? { ...item, ...patch } : item)));
  }

  async function uploadItem(item: UploadItem) {
    try {
      const body: FeatureUploadRequest = {
        file_name: item.file.name,
        content_base64: await readAsBase64(item.file),
      };
      const result = await api<FeatureUploadResult>("/feature/upload", body);
      updateItem(item.id, { status: "done", message: `${result.file_name} 로 저장됨` });
    } catch (uploadError) {
      updateItem(item.id, {
        status: "error",
        message: uploadError instanceof Error ? uploadError.message : "업로드에 실패했습니다.",
      });
    }
  }

  function addFiles(list: FileList | null) {
    if (!list) return;
    const incoming = Array.from(list);
    const accepted = incoming.filter(isAccepted);
    const sized = accepted.filter((file) => file.size <= MAX_UPLOAD_BYTES);
    setError(
      accepted.length < incoming.length
        ? `${ACCEPTED_EXTENSIONS.join(", ")} 파일만 업로드할 수 있습니다.`
        : sized.length < accepted.length
          ? "파일은 10MB 이하만 업로드할 수 있습니다."
          : "",
    );

    const fresh = sized
      .filter(
        (file) =>
          !items.some((item) => item.file.name === file.name && item.file.size === file.size),
      )
      .map<UploadItem>((file) => ({
        id: crypto.randomUUID(),
        file,
        status: "uploading",
        message: "업로드 중…",
      }));
    if (fresh.length === 0) return;
    setItems((prev) => [...prev, ...fresh]);
    fresh.forEach((item) => void uploadItem(item));
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    addFiles(event.dataTransfer.files);
  }

  if (!user) {
    return (
      <main className="mx-auto mt-6 w-full max-w-2xl">
        <Card className="items-center p-5 text-center sm:p-6">
          <h1 className="text-xl font-semibold">피처작업</h1>
          <p className="text-sm text-muted-foreground">
            파일 업로드는 로그인한 사용자만 이용할 수 있어요.
          </p>
          <Button asChild>
            <Link href="/login">로그인하기</Link>
          </Button>
        </Card>
      </main>
    );
  }

  return (
    <main className="mx-auto mt-6 w-full max-w-2xl">
      <Card className="p-5 sm:p-6">
        <div>
          <h1 className="text-xl font-semibold">피처작업</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            피처 엔지니어링에 사용할 데이터 파일을 업로드하세요.
          </p>
        </div>

        <div
          role="button"
          tabIndex={0}
          aria-label="파일 선택 또는 끌어다 놓기"
          onClick={() => inputRef.current?.click()}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              inputRef.current?.click();
            }
          }}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          className={`flex cursor-pointer flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50 ${
            dragging ? "border-primary bg-muted" : "border-border hover:bg-muted/60"
          }`}
        >
          <span className="flex size-12 items-center justify-center rounded-full border border-border bg-background dark:bg-input/30">
            <Upload className="size-5" aria-hidden="true" />
          </span>
          <div>
            <p className="text-sm font-medium">
              파일을 끌어다 놓거나 클릭해서 선택하세요
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              지원 형식: CSV, XLSX · 최대 10MB · 놓으면 바로 업로드됩니다
            </p>
          </div>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={ACCEPTED_EXTENSIONS.join(",")}
            className="hidden"
            onChange={(event) => {
              addFiles(event.target.files);
              event.target.value = "";
            }}
          />
        </div>

        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}

        {items.length > 0 && (
          <ul aria-label="업로드한 파일" className="grid gap-2">
            {items.map((item) => (
              <li
                key={item.id}
                className="flex items-center gap-3 rounded-lg border border-border px-3 py-2"
              >
                <FileSpreadsheet className="size-5 shrink-0 text-muted-foreground" aria-hidden="true" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{item.file.name}</p>
                  <p
                    role="status"
                    className={`flex items-center gap-1 text-xs ${
                      item.status === "error" ? "text-destructive" : "text-muted-foreground"
                    }`}
                  >
                    {item.status === "uploading" && (
                      <LoaderCircle className="size-3 animate-spin" aria-hidden="true" />
                    )}
                    {item.status === "done" && (
                      <CircleCheck className="size-3 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
                    )}
                    {item.status === "error" && <CircleAlert className="size-3" aria-hidden="true" />}
                    <span className="truncate">
                      {formatSize(item.file.size)} · {item.message}
                    </span>
                  </p>
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`${item.file.name} 목록에서 제거`}
                  disabled={item.status === "uploading"}
                  onClick={() => setItems((prev) => prev.filter((entry) => entry.id !== item.id))}
                >
                  <X aria-hidden="true" />
                </Button>
              </li>
            ))}
          </ul>
        )}

        <div className="flex items-center justify-end">
          <Button
            type="button"
            variant="outline"
            disabled={items.length === 0 || items.some((item) => item.status === "uploading")}
            onClick={() => {
              setItems([]);
              setError("");
            }}
          >
            목록 비우기
          </Button>
        </div>
      </Card>
    </main>
  );
}
