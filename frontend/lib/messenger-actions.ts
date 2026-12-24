import { api, ApiError } from "@/lib/api";
import type {
  CreateGroupRequest,
  EditMessageRequest,
  InviteMembersRequest,
  MarkReadRequest,
  MessengerAck,
  MessengerMessage,
  MessengerMessagePage,
  MessengerReadState,
  MessengerRoom,
  OpenDirectRequest,
  Reaction,
  ReactionRequest,
  RenameRoomRequest,
  RoomSettingsRequest,
  SendMessageRequest,
} from "@/lib/messenger-types";
import type { CharacterKey } from "@/store/auth-store";
import { useAuthStore } from "@/store/auth-store";
import { useMessengerStore } from "@/store/messenger-store";

// 메신저 API 호출과 화면 상태 반영. 모든 요청은 lib/api.ts 의 api() 로 백엔드(/messenger/*)만 거칩니다.

const PAGE_SIZE = 40;
const TYPING_THROTTLE_MS = 3000;

const store = () => useMessengerStore.getState();

/** 권한이 해제되었거나 로그아웃된 경우: 화면 캐시를 지우고 로그인 상태를 다시 확인합니다(메신저 버튼이 사라짐). */
export function revokeMessenger(): void {
  store().reset();
  void useAuthStore.getState().loadSession();
}

/** 오류 처리: 401·403 은 연결 종료, 그 밖에는 짧은 안내만 보여 줍니다. */
export function handleMessengerError(err: unknown, fallback = "요청을 처리하지 못했습니다."): void {
  if (err instanceof ApiError && (err.status === 401 || err.status === 403) && !isOwnershipError(err)) {
    revokeMessenger();
    return;
  }
  if (err instanceof ApiError && err.status === 404) {
    store().setNotice(err.message);
    return;
  }
  store().setNotice(err instanceof Error && err.message ? err.message : fallback);
}

// 본인 메시지가 아닌 수정·삭제(403)는 권한 해제가 아닙니다.
function isOwnershipError(err: ApiError): boolean {
  return err.status === 403 && err.message.includes("본인이 보낸 메시지");
}

export async function openRoom(roomId: string): Promise<void> {
  store().showRoom(roomId);
  const current = store().messages[roomId];
  const tasks: Promise<void>[] = [loadReads(roomId)];
  if (!current?.loaded) tasks.push(loadOlder(roomId));
  await Promise.all(tasks);
}

export async function loadOlder(roomId: string): Promise<void> {
  const current = store().messages[roomId];
  if (current?.loading || (current?.loaded && !current.hasMore)) return;
  store().setLoading(roomId, true);
  const before = current?.loaded ? current.items[0]?.message_id : undefined;
  const query = new URLSearchParams({ limit: String(PAGE_SIZE) });
  if (before) query.set("before", String(before));
  try {
    const page = await api<MessengerMessagePage>(`/messenger/rooms/${roomId}/messages?${query}`);
    store().prependPage(roomId, page.messages, page.has_more);
  } catch (err) {
    store().setLoading(roomId, false);
    handleMessengerError(err, "대화 기록을 불러오지 못했습니다.");
  }
}

export async function loadReads(roomId: string): Promise<void> {
  try {
    store().setReads(roomId, await api<MessengerReadState[]>(`/messenger/rooms/${roomId}/reads`));
  } catch (err) {
    handleMessengerError(err);
  }
}

async function deliver(roomId: string, payload: SendMessageRequest): Promise<void> {
  try {
    const message = await api<MessengerMessage>(`/messenger/rooms/${roomId}/messages`, payload);
    store().upsertMessages(roomId, [message]);
    markRead(roomId, message.message_id);
  } catch (err) {
    store().failPending(roomId, payload.client_message_id);
    // 네트워크 오류는 '다시 보내기'로 같은 client_message_id 를 보내 중복 없이 재시도합니다.
    if (err instanceof ApiError) handleMessengerError(err, "메시지를 보내지 못했습니다.");
  }
}

export function sendMessage(roomId: string, body: string): void {
  const text = body.trim();
  if (!text) return;
  const replyTo = store().replyTo[roomId] ?? null;
  const client_message_id = crypto.randomUUID();
  store().addPending({
    client_message_id,
    room_id: roomId,
    body: text,
    reply_to: replyTo
      ? {
          message_id: replyTo.message_id,
          visible: true,
          sender_name: replyTo.sender_name,
          preview: replyTo.body.slice(0, 120),
          deleted: replyTo.deleted,
        }
      : null,
    reply_to_id: replyTo?.message_id ?? null,
    created_at: new Date().toISOString(),
    failed: false,
  });
  store().setReplyTo(roomId, null);
  void deliver(roomId, { client_message_id, body: text, reply_to_id: replyTo?.message_id ?? null });
}

export function retrySend(roomId: string, clientMessageId: string): void {
  const pending = store().pending[roomId]?.find((p) => p.client_message_id === clientMessageId);
  if (!pending) return;
  store().retryPending(roomId, clientMessageId);
  void deliver(roomId, { client_message_id: clientMessageId, body: pending.body, reply_to_id: pending.reply_to_id });
}

async function updateMessage(roomId: string, path: string, body: object, fallback: string): Promise<boolean> {
  try {
    store().upsertMessages(roomId, [await api<MessengerMessage>(path, body)]);
    return true;
  } catch (err) {
    handleMessengerError(err, fallback);
    return false;
  }
}

export function editMessage(message: MessengerMessage, body: string): Promise<boolean> {
  const payload: EditMessageRequest = { body: body.trim() };
  return updateMessage(message.room_id, `/messenger/messages/${message.message_id}/edit`, payload, "메시지를 수정하지 못했습니다.");
}

export function deleteMessage(message: MessengerMessage): Promise<boolean> {
  return updateMessage(message.room_id, `/messenger/messages/${message.message_id}/delete`, {}, "메시지를 삭제하지 못했습니다.");
}

export function toggleReaction(message: MessengerMessage, reaction: Reaction): Promise<boolean> {
  const payload: ReactionRequest = { reaction };
  return updateMessage(message.room_id, `/messenger/messages/${message.message_id}/reactions`, payload, "반응을 남기지 못했습니다.");
}

const reading = new Map<string, number>();

/** 읽음 처리: 이미 보낸 위치보다 뒤일 때만 보냅니다. */
export function markRead(roomId: string, messageId: number): void {
  const state = store();
  const mine = state.me ? (state.reads[roomId]?.[state.me] ?? 0) : 0;
  if (messageId <= Math.max(mine, reading.get(roomId) ?? 0) && !state.rooms[roomId]?.unread_count) return;
  reading.set(roomId, messageId);
  state.markReadLocal(roomId, messageId);
  const payload: MarkReadRequest = { message_id: messageId };
  api<MessengerAck>(`/messenger/rooms/${roomId}/read`, payload).catch((err: unknown) => handleMessengerError(err));
}

const typingSentAt = new Map<string, number>();

export function notifyTyping(roomId: string): void {
  const now = Date.now();
  if (now - (typingSentAt.get(roomId) ?? 0) < TYPING_THROTTLE_MS) return;
  typingSentAt.set(roomId, now);
  api<MessengerAck>(`/messenger/rooms/${roomId}/typing`, {}).catch(() => {});
}

async function roomRequest<T extends object>(path: string, body: T, fallback: string): Promise<MessengerRoom | null> {
  try {
    const room = await api<MessengerRoom>(path, body);
    store().upsertRoom(room);
    return room;
  } catch (err) {
    handleMessengerError(err, fallback);
    return null;
  }
}

export async function createGroup(name: string, memberKeys: string[]): Promise<MessengerRoom | null> {
  const payload: CreateGroupRequest = { name: name.trim(), member_keys: memberKeys };
  const room = await roomRequest("/messenger/rooms/group", payload, "그룹 대화방을 만들지 못했습니다.");
  if (room) void openRoom(room.room_id);
  return room;
}

export async function openDirect(memberKey: string): Promise<MessengerRoom | null> {
  const payload: OpenDirectRequest = { member_key: memberKey };
  const room = await roomRequest("/messenger/rooms/direct", payload, "1:1 대화방을 열지 못했습니다.");
  if (room) void openRoom(room.room_id);
  return room;
}

const READY_TIMEOUT_MS = 10_000;

/** 메신저 첫 연결(팀원·방 목록)이 끝날 때까지 기다립니다. 시간 안에 안 되면 false */
function whenReady(): Promise<boolean> {
  if (store().status === "ready") return Promise.resolve(true);
  return new Promise((resolve) => {
    const timer = window.setTimeout(() => {
      unsubscribe();
      resolve(false);
    }, READY_TIMEOUT_MS);
    const unsubscribe = useMessengerStore.subscribe((state) => {
      if (state.status !== "ready") return;
      window.clearTimeout(timer);
      unsubscribe();
      resolve(true);
    });
  });
}

/** OFFICE 의 캐릭터·명패를 눌렀을 때: 그 자리의 팀원과 1:1 대화. 내 자리면 메신저만 엽니다. */
export async function openDirectByCharacter(character: CharacterKey): Promise<void> {
  store().setOpen(true);
  // 페이지를 막 연 직후라 아직 연결 중이면 끝날 때까지 기다립니다.
  if (!(await whenReady())) return;
  const state = store();
  const member = state.members.find((m) => m.character_key === character);
  if (!member) {
    state.setOpen(true);
    state.setNotice("이 자리의 팀원과는 아직 대화할 수 없습니다.");
    return;
  }
  if (member.member_key === state.me) {
    state.setOpen(true);
    return;
  }
  const existing = Object.values(state.rooms).find(
    (room) => room.kind === "direct" && room.member_keys.includes(member.member_key),
  );
  if (existing) void openRoom(existing.room_id);
  else void openDirect(member.member_key);
}

export function renameRoom(roomId: string, name: string): Promise<MessengerRoom | null> {
  const payload: RenameRoomRequest = { name: name.trim() };
  return roomRequest(`/messenger/rooms/${roomId}/rename`, payload, "이름을 바꾸지 못했습니다.");
}

export function inviteMembers(roomId: string, memberKeys: string[]): Promise<MessengerRoom | null> {
  const payload: InviteMembersRequest = { member_keys: memberKeys };
  return roomRequest(`/messenger/rooms/${roomId}/invite`, payload, "팀원을 초대하지 못했습니다.");
}

export function updateSettings(roomId: string, settings: RoomSettingsRequest): Promise<MessengerRoom | null> {
  return roomRequest(`/messenger/rooms/${roomId}/settings`, settings, "설정을 바꾸지 못했습니다.");
}

export async function leaveRoom(roomId: string): Promise<boolean> {
  try {
    await api<MessengerAck>(`/messenger/rooms/${roomId}/leave`, {});
    store().removeRoom(roomId);
    return true;
  } catch (err) {
    handleMessengerError(err, "대화방을 나가지 못했습니다.");
    return false;
  }
}
