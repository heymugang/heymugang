import { create } from "zustand";
import { clearFileCache, releaseUrl } from "@/lib/messenger-files";
import type {
  AttachmentKind,
  MessengerBootstrap,
  MessengerMember,
  MessengerMessage,
  MessengerPin,
  MessengerPolling,
  MessengerReadState,
  MessengerReply,
  MessengerRoom,
  MessengerSync,
} from "@/lib/messenger-types";

// HEYMUGANG TEAM 메신저 화면 상태. 메모리에만 두고 브라우저 저장소(웹 스토리지·쿠키)에 남기지 않습니다.
// 상단 레이아웃(AppShell)에 한 번만 붙어 있어 페이지를 옮겨도 방·작성 중 글·스크롤 위치가 유지되고,
// 로그아웃·권한 해제 시 reset() 으로 모두 지웁니다.

export type RoomMessages = { items: MessengerMessage[]; hasMore: boolean; loaded: boolean; loading: boolean };

/** 보낼 첨부파일(메모리에만 둠). preview_url 은 이미지 미리보기용 Blob URL */
export type DraftAttachment = {
  file_name: string;
  size_bytes: number;
  kind: AttachmentKind;
  content_base64: string;
  preview_url: string | null;
};

/** 보내는 중(또는 실패한) 메시지. 성공하면 같은 client_message_id 의 실제 메시지로 바뀝니다. */
export type PendingMessage = {
  client_message_id: string;
  room_id: string;
  body: string;
  reply_to: MessengerReply | null;
  reply_to_id: number | null;
  mention_keys: string[];
  attachment: DraftAttachment | null;
  created_at: string;
  failed: boolean;
};

/** 검색 결과·공지에서 고른 메시지로 이동(token 이 바뀌면 다시 이동) */
export type JumpTarget = { roomId: string; messageId: number; token: number };

export type MessengerView = "list" | "room";

/** PC 메신저 창의 위치·크기(px). 메모리에만 두고 다시 열 때 그대로 씁니다 */
export type MessengerFrame = { left: number; top: number; width: number; height: number };

type MessengerData = {
  status: "idle" | "loading" | "ready" | "error";
  me: string | null;
  members: MessengerMember[];
  rooms: Record<string, MessengerRoom>;
  messages: Record<string, RoomMessages>;
  pending: Record<string, PendingMessage[]>;
  /** 방 → 회원 키 → 마지막으로 읽은 메시지 ID */
  reads: Record<string, Record<string, number>>;
  typing: Record<string, string[]>;
  unreadTotal: number;
  cursor: number;
  polling: MessengerPolling;
  // 화면
  open: boolean;
  maximized: boolean;
  frame: MessengerFrame | null;
  view: MessengerView;
  activeRoomId: string | null;
  drafts: Record<string, string>;
  /** 방별 스크롤 위치(맨 아래에서 떨어진 px). 없으면 맨 아래 */
  scroll: Record<string, number>;
  replyTo: Record<string, MessengerMessage | null>;
  editing: Record<string, MessengerMessage | null>;
  attachments: Record<string, DraftAttachment | null>;
  jumpTo: JumpTarget | null;
  searchOpen: boolean;
  notice: string | null;
};

type MessengerActions = {
  applyBootstrap: (data: MessengerBootstrap) => void;
  applySync: (data: MessengerSync) => void;
  setStatus: (status: MessengerData["status"]) => void;
  upsertRoom: (room: MessengerRoom) => void;
  removeRoom: (roomId: string) => void;
  upsertMessages: (roomId: string, messages: MessengerMessage[]) => void;
  prependPage: (roomId: string, messages: MessengerMessage[], hasMore: boolean) => void;
  setLoading: (roomId: string, loading: boolean) => void;
  setReads: (roomId: string, states: MessengerReadState[]) => void;
  markReadLocal: (roomId: string, messageId: number) => void;
  addPending: (message: PendingMessage) => void;
  failPending: (roomId: string, clientMessageId: string) => void;
  retryPending: (roomId: string, clientMessageId: string) => void;
  dropPending: (roomId: string, clientMessageId: string) => void;
  setOpen: (open: boolean) => void;
  setMaximized: (maximized: boolean) => void;
  setFrame: (frame: MessengerFrame) => void;
  showRoom: (roomId: string) => void;
  showList: () => void;
  setDraft: (roomId: string, text: string) => void;
  setScroll: (roomId: string, fromBottom: number) => void;
  setReplyTo: (roomId: string, message: MessengerMessage | null) => void;
  setEditing: (roomId: string, message: MessengerMessage | null) => void;
  setAttachment: (roomId: string, attachment: DraftAttachment | null) => void;
  setRoomPins: (roomId: string, pins: MessengerPin[]) => void;
  jump: (roomId: string, messageId: number) => void;
  clearJump: (token: number) => void;
  setSearchOpen: (open: boolean) => void;
  setNotice: (notice: string | null) => void;
  reset: () => void;
};

const DEFAULT_POLLING: MessengerPolling = { open_seconds: 3, idle_seconds: 15, members_refresh_seconds: 60 };

const INITIAL: MessengerData = {
  status: "idle",
  me: null,
  members: [],
  rooms: {},
  messages: {},
  pending: {},
  reads: {},
  typing: {},
  unreadTotal: 0,
  cursor: 0,
  polling: DEFAULT_POLLING,
  open: false,
  maximized: false,
  frame: null,
  view: "list",
  activeRoomId: null,
  drafts: {},
  scroll: {},
  replyTo: {},
  editing: {},
  attachments: {},
  jumpTo: null,
  searchOpen: false,
  notice: null,
};

const EMPTY_ROOM: RoomMessages = { items: [], hasMore: true, loaded: false, loading: false };

/** message_id 로 중복을 없애고 오래된 순으로 정렬합니다(같은 이벤트를 두 번 받아도 한 번만 보임). */
function merge(items: MessengerMessage[], incoming: MessengerMessage[]): MessengerMessage[] {
  const byId = new Map(items.map((item) => [item.message_id, item]));
  for (const message of incoming) byId.set(message.message_id, message);
  return [...byId.values()].sort((a, b) => a.message_id - b.message_id);
}

function unreadTotal(rooms: Record<string, MessengerRoom>): number {
  // 알림을 끈 방도 나를 부른 @멘션은 셉니다(백엔드 unread_total 과 같은 기준).
  return Object.values(rooms).reduce((sum, room) => sum + (room.muted ? room.mention_count : room.unread_count), 0);
}

/** 보내기가 끝났거나 취소된 첨부의 미리보기 URL 해제 */
function releasePending(items: PendingMessage[] | undefined, keep: (item: PendingMessage) => boolean): PendingMessage[] {
  const next: PendingMessage[] = [];
  for (const item of items ?? []) {
    if (keep(item)) next.push(item);
    else if (item.attachment?.preview_url) releaseUrl(item.attachment.preview_url);
  }
  return next;
}

function withoutKey<T>(record: Record<string, T>, key: string): Record<string, T> {
  const next = { ...record };
  delete next[key];
  return next;
}

export const useMessengerStore = create<MessengerData & MessengerActions>()((set) => ({
  ...INITIAL,

  applyBootstrap: (data) =>
    set((state) => {
      const rooms = Object.fromEntries(data.rooms.map((room) => [room.room_id, room]));
      const keep = (roomId: string) => roomId in rooms;
      const pick = <T,>(record: Record<string, T>) =>
        Object.fromEntries(Object.entries(record).filter(([roomId]) => keep(roomId)));
      const activeRoomId = state.activeRoomId && keep(state.activeRoomId) ? state.activeRoomId : null;
      return {
        status: "ready",
        me: data.me,
        members: data.members,
        rooms,
        unreadTotal: data.unread_total,
        cursor: data.cursor,
        polling: data.polling,
        // 다시 받은 경우(재연결·초기화) 이미 불러온 메시지는 남기되, 더는 참여하지 않는 방은 지웁니다.
        messages: pick(state.messages),
        pending: pick(state.pending),
        reads: pick(state.reads),
        typing: {},
        activeRoomId,
        view: activeRoomId ? state.view : "list",
      };
    }),

  applySync: (data) =>
    set((state) => {
      const rooms = { ...state.rooms };
      for (const room of data.rooms) rooms[room.room_id] = room;
      let messages = state.messages;
      let reads = state.reads;
      let pending = state.pending;
      for (const roomId of data.removed_room_ids) {
        delete rooms[roomId];
        messages = withoutKey(messages, roomId);
        reads = withoutKey(reads, roomId);
        pending = withoutKey(pending, roomId);
      }
      const byRoom = new Map<string, MessengerMessage[]>();
      for (const message of data.messages) {
        if (!(message.room_id in rooms)) continue;
        byRoom.set(message.room_id, [...(byRoom.get(message.room_id) ?? []), message]);
      }
      if (byRoom.size) messages = { ...messages };
      for (const [roomId, incoming] of byRoom) {
        const current = messages[roomId];
        // 아직 열지 않은 방은 방 목록(미리보기·읽지 않은 수)만 바꾸고, 열 때 최신 기록을 불러옵니다.
        if (!current?.loaded) continue;
        const oldest = current.items[0]?.message_id ?? 0;
        const visible = incoming.filter((m) => !current.hasMore || m.message_id >= oldest);
        messages[roomId] = { ...current, items: merge(current.items, visible) };
        const sent = new Set(incoming.filter((m) => m.mine).map((m) => m.client_message_id));
        if (sent.size && pending[roomId]) {
          pending = { ...pending, [roomId]: releasePending(pending[roomId], (p) => !sent.has(p.client_message_id)) };
        }
      }
      if (data.reads.length) reads = { ...reads };
      for (const read of data.reads) {
        if (!(read.room_id in rooms)) continue;
        const current = reads[read.room_id] ?? {};
        reads[read.room_id] = {
          ...current,
          [read.member_key]: Math.max(current[read.member_key] ?? 0, read.last_read_message_id),
        };
      }
      const typing: Record<string, string[]> = {};
      for (const row of data.typing) typing[row.room_id] = [...(typing[row.room_id] ?? []), row.member_key];
      const activeGone = state.activeRoomId !== null && !(state.activeRoomId in rooms);
      return {
        rooms,
        messages,
        reads,
        pending,
        typing,
        cursor: data.cursor,
        unreadTotal: data.unread_total ?? unreadTotal(rooms),
        members: data.members ?? state.members,
        activeRoomId: activeGone ? null : state.activeRoomId,
        view: activeGone ? "list" : state.view,
        notice: activeGone ? "참여 중인 대화방이 아니어서 목록으로 돌아왔습니다." : state.notice,
      };
    }),

  setStatus: (status) => set({ status }),

  upsertRoom: (room) =>
    set((state) => {
      const rooms = { ...state.rooms, [room.room_id]: room };
      return { rooms, unreadTotal: unreadTotal(rooms) };
    }),

  removeRoom: (roomId) =>
    set((state) => {
      const rooms = withoutKey(state.rooms, roomId);
      const active = state.activeRoomId === roomId;
      return {
        rooms,
        messages: withoutKey(state.messages, roomId),
        reads: withoutKey(state.reads, roomId),
        pending: withoutKey(state.pending, roomId),
        drafts: withoutKey(state.drafts, roomId),
        unreadTotal: unreadTotal(rooms),
        activeRoomId: active ? null : state.activeRoomId,
        view: active ? "list" : state.view,
      };
    }),

  upsertMessages: (roomId, incoming) =>
    set((state) => {
      // 아직 불러오지 않은 방이면 '불러오지 않음' 상태를 유지해, 열 때 최신 기록을 받아 합칩니다.
      const current = state.messages[roomId] ?? EMPTY_ROOM;
      const sent = new Set(incoming.filter((m) => m.mine).map((m) => m.client_message_id));
      return {
        messages: { ...state.messages, [roomId]: { ...current, items: merge(current.items, incoming) } },
        pending: {
          ...state.pending,
          [roomId]: releasePending(state.pending[roomId], (p) => !sent.has(p.client_message_id)),
        },
      };
    }),

  prependPage: (roomId, page, hasMore) =>
    set((state) => {
      const current = state.messages[roomId] ?? EMPTY_ROOM;
      return {
        messages: {
          ...state.messages,
          [roomId]: { items: merge(current.items, page), hasMore, loaded: true, loading: false },
        },
      };
    }),

  setLoading: (roomId, loading) =>
    set((state) => ({
      messages: { ...state.messages, [roomId]: { ...(state.messages[roomId] ?? EMPTY_ROOM), loading } },
    })),

  setReads: (roomId, states) =>
    set((state) => ({
      reads: {
        ...state.reads,
        [roomId]: Object.fromEntries(states.map((row) => [row.member_key, row.last_read_message_id])),
      },
    })),

  markReadLocal: (roomId, messageId) =>
    set((state) => {
      const room = state.rooms[roomId];
      if (!room || !state.me) return {};
      const rooms = { ...state.rooms, [roomId]: { ...room, unread_count: 0, mention_count: 0 } };
      const current = state.reads[roomId] ?? {};
      return {
        rooms,
        unreadTotal: unreadTotal(rooms),
        reads: { ...state.reads, [roomId]: { ...current, [state.me]: Math.max(current[state.me] ?? 0, messageId) } },
      };
    }),

  addPending: (message) =>
    set((state) => ({
      pending: { ...state.pending, [message.room_id]: [...(state.pending[message.room_id] ?? []), message] },
    })),

  failPending: (roomId, clientMessageId) =>
    set((state) => ({
      pending: {
        ...state.pending,
        [roomId]: (state.pending[roomId] ?? []).map((p) =>
          p.client_message_id === clientMessageId ? { ...p, failed: true } : p,
        ),
      },
    })),

  retryPending: (roomId, clientMessageId) =>
    set((state) => ({
      pending: {
        ...state.pending,
        [roomId]: (state.pending[roomId] ?? []).map((p) =>
          p.client_message_id === clientMessageId ? { ...p, failed: false } : p,
        ),
      },
    })),

  dropPending: (roomId, clientMessageId) =>
    set((state) => ({
      pending: {
        ...state.pending,
        [roomId]: releasePending(state.pending[roomId], (p) => p.client_message_id !== clientMessageId),
      },
    })),

  setOpen: (open) => set({ open }),
  setMaximized: (maximized) => set({ maximized }),
  setFrame: (frame) => set({ frame }),
  showRoom: (roomId) => set({ activeRoomId: roomId, view: "room", open: true }),
  showList: () => set({ view: "list" }),
  setDraft: (roomId, text) => set((state) => ({ drafts: { ...state.drafts, [roomId]: text } })),
  setScroll: (roomId, fromBottom) => set((state) => ({ scroll: { ...state.scroll, [roomId]: fromBottom } })),
  setReplyTo: (roomId, message) =>
    set((state) => ({
      replyTo: { ...state.replyTo, [roomId]: message },
      editing: message ? { ...state.editing, [roomId]: null } : state.editing,
    })),
  setEditing: (roomId, message) =>
    set((state) => ({
      editing: { ...state.editing, [roomId]: message },
      replyTo: message ? { ...state.replyTo, [roomId]: null } : state.replyTo,
    })),
  setAttachment: (roomId, attachment) =>
    set((state) => {
      const previous = state.attachments[roomId];
      // 바꾸거나 지운 미리보기는 해제(보내는 중인 메시지로 넘어간 것은 그쪽에서 해제)
      if (previous?.preview_url && previous.preview_url !== attachment?.preview_url) {
        const inFlight = (state.pending[roomId] ?? []).some((p) => p.attachment?.preview_url === previous.preview_url);
        if (!inFlight) releaseUrl(previous.preview_url);
      }
      return { attachments: { ...state.attachments, [roomId]: attachment } };
    }),
  setRoomPins: (roomId, pins) =>
    set((state) => {
      const room = state.rooms[roomId];
      return room ? { rooms: { ...state.rooms, [roomId]: { ...room, pins } } } : {};
    }),
  jump: (roomId, messageId) =>
    set((state) => ({ jumpTo: { roomId, messageId, token: (state.jumpTo?.token ?? 0) + 1 }, searchOpen: false })),
  clearJump: (token) => set((state) => (state.jumpTo?.token === token ? { jumpTo: null } : {})),
  setSearchOpen: (searchOpen) => set({ searchOpen }),
  setNotice: (notice) => set({ notice }),
  reset: () => {
    // 로그아웃·권한 해제: 화면 상태와 첨부 미리보기(Blob URL)를 모두 지웁니다.
    clearFileCache();
    // 창 위치·크기는 개인 정보가 아닌 화면 배치이므로 유지합니다.
    set((state) => ({ ...INITIAL, frame: state.frame }));
  },
}));
