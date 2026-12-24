// 메신저 첨부파일 화면 캐시: 백엔드(/messenger/attachments/{id})에서 받은 파일을 메모리의 Blob URL 로만 둡니다.
// 브라우저 저장소에 남기지 않고, 로그아웃·권한 해제(store reset) 때 clearFileCache() 로 모두 해제합니다.

type Entry = { url: string; type: string };

const urls = new Map<string, Promise<Entry>>();
const created = new Set<string>();

function bytesOf(base64: string): Uint8Array<ArrayBuffer> {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

/** base64 → Blob URL(직접 만든 URL 은 clearFileCache 가 해제) */
export function objectUrl(base64: string, type: string): string {
  const url = URL.createObjectURL(new Blob([bytesOf(base64)], { type }));
  created.add(url);
  return url;
}

/** 같은 첨부는 한 번만 받아 Blob URL 을 함께 씁니다. 실패하면 다음에 다시 받습니다. */
export function cachedFileUrl(id: string, load: () => Promise<{ content_base64: string; content_type: string }>): Promise<Entry> {
  const existing = urls.get(id);
  if (existing) return existing;
  const task = load().then((file) => ({ url: objectUrl(file.content_base64, file.content_type), type: file.content_type }));
  urls.set(id, task);
  task.catch(() => urls.delete(id));
  return task;
}

/** 내려받기: 링크를 눌러 저장(우편함 첨부와 같은 방식) */
export function saveUrl(url: string, fileName: string): void {
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  document.body.append(link);
  link.click();
  link.remove();
}

/** 고른 파일 → base64(앞의 data:...;base64, 를 뺀 값) */
export function readAsBase64(file: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const value = typeof reader.result === "string" ? reader.result : "";
      resolve(value.slice(value.indexOf(",") + 1));
    };
    reader.onerror = () => reject(reader.error ?? new Error("파일을 읽지 못했습니다."));
    reader.readAsDataURL(file);
  });
}

export function rememberUrl(url: string): void {
  created.add(url);
}

export function releaseUrl(url: string): void {
  if (!created.delete(url)) return;
  URL.revokeObjectURL(url);
}

export function clearFileCache(): void {
  for (const url of created) URL.revokeObjectURL(url);
  created.clear();
  urls.clear();
}
