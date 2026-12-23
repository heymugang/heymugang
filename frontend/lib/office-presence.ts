import { api } from "@/lib/api";
import type { CharacterKey } from "@/store/auth-store";

// HEYMUGANG OFFICE 접속 상태 API 계약: backend/spokes/office/model/presence_model.py 와 필드명이 같아야 합니다.
export type PresenceConnection = { connection_id: string };
export type PresenceAck = { ok: true; heartbeat_seconds: number };
export type SeatPresence = { character_key: CharacterKey; online: boolean };
export type OfficePresence = {
  seats: SeatPresence[];
  ttl_seconds: number;
  poll_seconds: number;
  available: boolean;
};

// 탭(페이지 로드)마다 새로 만드는 무작위 연결 ID. 메모리에만 두고 브라우저 저장소에 남기지 않으며, 탭을 닫으면 사라집니다.
// 같은 계정의 여러 기기·탭은 각자 다른 ID 로 heartbeat 를 보내고, 하나라도 살아 있으면 자리에 앉아 있는 것으로 봅니다.
let connectionId: string | null = null;
// 로그아웃 중에는 heartbeat 를 보내지 않습니다(나가기 직후 heartbeat 가 자리를 다시 채우는 경합 방지).
let leaving = false;

function currentConnection(): PresenceConnection {
  connectionId ??= crypto.randomUUID();
  return { connection_id: connectionId };
}

// 이 탭이 자리에 앉은 상태로 바뀌었을 때(첫 heartbeat 성공, 끊겼다가 복구) 같은 탭의 OFFICE 화면이 바로 다시 읽도록 알립니다.
let seated = false;
const seatedListeners = new Set<() => void>();

export function onSeated(listener: () => void): () => void {
  seatedListeners.add(listener);
  return () => {
    seatedListeners.delete(listener);
  };
}

/** 로그인한 OWNER·ADMIN 의 화면이 열릴 때 heartbeat 를 다시 허용합니다. */
export function resumePresence(): void {
  leaving = false;
}

export async function sendHeartbeat(): Promise<void> {
  if (leaving) return;
  try {
    await api<PresenceAck>("/office/presence/heartbeat", currentConnection());
  } catch (err) {
    seated = false;
    throw err;
  }
  if (!seated) {
    seated = true;
    seatedListeners.forEach((listener) => listener());
  }
}

/** 로그아웃 직전에 이 탭의 연결을 바로 지웁니다. 실패해도 만료 시간(TTL)이 지나면 공석이 됩니다. */
export async function leaveOffice(): Promise<void> {
  leaving = true;
  seated = false;
  if (!connectionId) return;
  await api("/office/presence/leave", currentConnection()).catch(() => {});
}
