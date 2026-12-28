import { api, ApiError } from "@/lib/api";
import { cachedFileUrl, readAsBase64, rememberUrl } from "@/lib/messenger-files";
import type {
  CreateGroupRequest,
  EditMessageRequest,
  InviteMembersRequest,
  MarkReadRequest,
  MessengerAck,
  MessengerAttachmentFile,
  MessengerMessage,
  MessengerMessagePage,
  MessengerPin,
  MessengerReadState,
  MessengerRoom,
  MessengerSearchResult,
  OpenDirectRequest,
  PinRequest,
  Reaction,
  ReactionRequest,
  RenameRoomRequest,
  RoomSettingsRequest,
  SendMessageRequest,
} from "@/lib/messenger-types";
import { MAX_ATTACHMENT_BYTES } from "@/lib/messenger-types";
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

/** 본문의 @이름 중 이 방 참여자(나 제외)만 멘션 키로 바꿉니다. 긴 이름부터 맞춰 "@무강팀"이 "@무강"으로 잘리지 않게 합니다. */
export function mentionKeysFor(roomId: string, body: string): string[] {
  const state = store();
  const room = state.rooms[roomId];
  if (!room || !body.includes("@")) return [];
  const candidates = state.members
    .filter((m) => m.member_key !== state.me && room.member_keys.includes(m.member_key))
    .sort((a, b) => b.display_name.length - a.display_name.length);
  const keys: string[] = [];
  let rest = body;
  for (const member of candidates) {
    const token = `@${member.display_name}`;
    if (rest.includes(token)) {
      keys.push(member.member_key);
      rest = rest.split(token).join(" ");
    }
  }
  return keys;
}

function replyPreview(roomId: string) {
  const replyTo = store().replyTo[roomId] ?? null;
  if (!replyTo) return null;
  return {
    message_id: replyTo.message_id,
    visible: true,
    sender_name: replyTo.sender_name,
    preview: (replyTo.body || (replyTo.attachment ? `📎 ${replyTo.attachment.file_name}` : "")).slice(0, 120),
    deleted: replyTo.deleted,
  };
}

const IMAGE_TYPES: Record<string, string> = { "image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif", "image/webp": ".webp" };

/**
 * 첨부 준비(파일 고르기·끌어다 놓기·Ctrl+V 붙여넣기 공통): 3MB 를 넘으면 안내만 하고, 이미지는 미리보기를 만듭니다.
 * 형식이 맞는지는 백엔드가 파일 내용으로 다시 확인합니다.
 */
export async function attachFile(roomId: string, file: File, pasted = false): Promise<void> {
  if (file.size === 0) return store().setNotice("빈 파일은 보낼 수 없습니다.");
  if (file.size > MAX_ATTACHMENT_BYTES) return store().setNotice("첨부파일은 3MB 이하만 보낼 수 있습니다.");
  let content_base64: string;
  try {
    content_base64 = await readAsBase64(file);
  } catch {
    return store().setNotice("파일을 읽지 못했습니다.");
  }
  const extension = IMAGE_TYPES[file.type];
  const stamp = new Date().toISOString().slice(0, 19).replace(/[-:T]/g, "");
  // 붙여넣은 스크린샷은 이름이 image.png 처럼 겹치므로 시각을 붙입니다.
  const file_name = pasted && extension ? `screenshot-${stamp}${extension}` : file.name || `file-${stamp}`;
  const preview_url = extension ? URL.createObjectURL(file) : null;
  if (preview_url) rememberUrl(preview_url);
  store().setAttachment(roomId, { file_name, size_bytes: file.size, kind: extension ? "image" : "file", content_base64, preview_url });
}

/** 보내기: 본문·첨부 중 하나는 있어야 합니다. 첨부는 방마다 하나(입력창 위 미리보기)입니다. */
export function sendMessage(roomId: string, body: string): boolean {
  const text = body.trim();
  const attachment = store().attachments[roomId] ?? null;
  if (!text && !attachment) return false;
  const reply = replyPreview(roomId);
  const mention_keys = mentionKeysFor(roomId, text);
  const client_message_id = crypto.randomUUID();
  store().addPending({
    client_message_id,
    room_id: roomId,
    body: text,
    reply_to: reply,
    reply_to_id: reply?.message_id ?? null,
    mention_keys,
    attachment,
    created_at: new Date().toISOString(),
    failed: false,
  });
  store().setReplyTo(roomId, null);
  // 첨부는 보내는 중인 메시지로 옮겼으므로 미리보기 URL 은 그쪽에서 해제합니다.
  useMessengerStore.setState((state) => ({ attachments: { ...state.attachments, [roomId]: null } }));
  void deliver(roomId, {
    client_message_id,
    body: text,
    reply_to_id: reply?.message_id ?? null,
    mention_keys,
    attachment: attachment ? { file_name: attachment.file_name, content_base64: attachment.content_base64 } : null,
  });
  return true;
}

export function retrySend(roomId: string, clientMessageId: string): void {
  const pending = store().pending[roomId]?.find((p) => p.client_message_id === clientMessageId);
  if (!pending) return;
  store().retryPending(roomId, clientMessageId);
  void deliver(roomId, {
    client_message_id: clientMessageId,
    body: pending.body,
    reply_to_id: pending.reply_to_id,
    mention_keys: pending.mention_keys,
    attachment: pending.attachment
      ? { file_name: pending.attachment.file_name, content_base64: pending.attachment.content_base64 }
      : null,
  });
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
  const text = body.trim();
  const payload: EditMessageRequest = { body: text, mention_keys: mentionKeysFor(message.room_id, text) };
  return updateMessage(message.room_id, `/messenger/messages/${message.message_id}/edit`, payload, "메시지를 수정하지 못했습니다.");
}

export function deleteMessage(message: MessengerMessage): Promise<boolean> {
  return updateMessage(message.room_id, `/messenger/messages/${message.message_id}/delete`, {}, "메시지를 삭제하지 못했습니다.");
}

export function toggleReaction(message: MessengerMessage, reaction: Reaction): Promise<boolean> {
  const payload: ReactionRequest = { reaction };
  return updateMessage(message.room_id, `/messenger/messages/${message.message_id}/reactions`, payload, "반응을 남기지 못했습니다.");
}

/** 공지 고정/해제: 방 위쪽 공지를 바로 바꾸고, 다른 팀원 화면은 동기화로 바뀝니다. */
export async function setPin(message: MessengerMessage, pinned: boolean): Promise<boolean> {
  if (!pinned) return unpinMessage(message.room_id, message.message_id);
  const payload: PinRequest = { pinned };
  const ok = await updateMessage(message.room_id, `/messenger/messages/${message.message_id}/pin`, payload, "공지를 바꾸지 못했습니다.");
  const room = store().rooms[message.room_id];
  if (!ok || !room) return ok;
  const others = room.pins.filter((pin) => pin.message_id !== message.message_id);
  const me = store().members.find((m) => m.member_key === store().me);
  const pin: MessengerPin = {
    message_id: message.message_id,
    sender_name: message.sender_name,
    preview: (message.body || (message.attachment ? `📎 ${message.attachment.file_name}` : "")).slice(0, 120),
    pinned_by_name: me?.display_name ?? "나",
    pinned_at: new Date().toISOString(),
  };
  store().setRoomPins(message.room_id, [pin, ...others]);
  return ok;
}

/** 공지 해제(방 위쪽 공지 목록에서도 쓸 수 있도록 메시지 ID 로) */
export async function unpinMessage(roomId: string, messageId: number): Promise<boolean> {
  const payload: PinRequest = { pinned: false };
  const ok = await updateMessage(roomId, `/messenger/messages/${messageId}/pin`, payload, "공지를 해제하지 못했습니다.");
  const room = store().rooms[roomId];
  if (ok && room) store().setRoomPins(roomId, room.pins.filter((pin) => pin.message_id !== messageId));
  return ok;
}

/** 메시지 검색(roomId 가 없으면 참여 중인 모든 방). 내가 볼 수 있는 기록만 옵니다. */
export async function searchMessages(query: string, roomId: string | null): Promise<MessengerMessage[] | null> {
  const params = new URLSearchParams({ q: query });
  if (roomId) params.set("room_id", roomId);
  try {
    return (await api<MessengerSearchResult>(`/messenger/search?${params}`)).messages;
  } catch (err) {
    handleMessengerError(err, "검색하지 못했습니다.");
    return null;
  }
}

/** 첨부파일 → 화면용 Blob URL(한 번만 받음) */
export function attachmentUrl(attachmentId: string): Promise<{ url: string; type: string }> {
  return cachedFileUrl(attachmentId, () => api<MessengerAttachmentFile>(`/messenger/attachments/${attachmentId}`));
}

/** 검색 결과·공지에서 고른 메시지로: 방을 열고 그 메시지까지 이전 기록을 불러와 보여 줍니다. */
export function jumpToMessage(roomId: string, messageId: number): void {
  void openRoom(roomId);
  store().jump(roomId, messageId);
}

const reading = new Map<string, number>();

/** 읽음 처리: 이미 보낸 위치보다 뒤일 때만 보냅니다. */
export function markRead(roomId: string, messageId: number): void {
  const state = store();
  const mine = state.me ? (state.reads[roomId]?.[state.me] ?? 0) : 0;
  const room = state.rooms[roomId];
  if (messageId <= Math.max(mine, reading.get(roomId) ?? 0) && !room?.unread_count && !room?.mention_count) return;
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
