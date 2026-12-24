import type { CharacterKey } from "@/store/auth-store";

// HEYMUGANG TEAM 메신저 API 계약: backend/spokes/messenger/use_cases/dtos/messenger_dto.py 와 필드명이 같아야 합니다.
// 회원은 UUID 대신 서버가 만든 불투명 키(member_key)로만 주고받습니다.

export type RoomKind = "team" | "group" | "direct";
export type Reaction = "heart" | "thumbs_up" | "thumbs_down" | "laugh" | "exclamation" | "question";

export type MessengerMember = {
  member_key: string;
  display_name: string;
  character_key: CharacterKey | null;
  role: string;
  online: boolean;
};

export type MessengerLastMessage = {
  message_id: number;
  sender_key: string | null;
  sender_name: string;
  preview: string;
  deleted: boolean;
};

/** 공지 고정(가장 최근 것이 방 위쪽 공지로 보임) */
export type MessengerPin = {
  message_id: number;
  sender_name: string;
  preview: string;
  pinned_by_name: string;
  pinned_at: string;
};

export type MessengerRoom = {
  room_id: string;
  kind: RoomKind;
  name: string;
  member_keys: string[];
  pinned: boolean;
  muted: boolean;
  unread_count: number;
  /** 읽지 않은 메시지 중 나를 @멘션한 수(알림을 끈 방도 배지에 셈) */
  mention_count: number;
  last_message: MessengerLastMessage | null;
  last_message_at: string;
  joined_at: string;
  pins: MessengerPin[];
};

export type MessengerReply = {
  message_id: number;
  visible: boolean;
  sender_name: string;
  preview: string;
  deleted: boolean;
};

export type MessengerReactionSummary = {
  reaction: Reaction;
  count: number;
  member_keys: string[];
  member_names: string[];
  reacted_by_me: boolean;
};

export type AttachmentKind = "image" | "file";

export type MessengerAttachment = {
  attachment_id: string;
  file_name: string;
  content_type: string;
  size_bytes: number;
  kind: AttachmentKind;
};

export type MessengerMention = { member_key: string; display_name: string };

export type MessengerMessage = {
  message_id: number;
  room_id: string;
  client_message_id: string;
  sender_key: string | null;
  sender_name: string;
  sender_character_key: CharacterKey | null;
  mine: boolean;
  body: string;
  created_at: string;
  edited_at: string | null;
  deleted: boolean;
  reply_to: MessengerReply | null;
  reactions: MessengerReactionSummary[];
  attachment: MessengerAttachment | null;
  mentions: MessengerMention[];
  mentions_me: boolean;
  pinned: boolean;
};

export type MessengerMessagePage = { messages: MessengerMessage[]; has_more: boolean };

export type MessengerSearchResult = { query: string; messages: MessengerMessage[] };

/** 첨부파일 내용(우편함 첨부와 같은 방식: base64) */
export type MessengerAttachmentFile = {
  file_name: string;
  content_type: string;
  size_bytes: number;
  content_base64: string;
};

export type MessengerReadState = { room_id: string; member_key: string; last_read_message_id: number };

export type MessengerTyping = { room_id: string; member_key: string };

export type MessengerPolling = { open_seconds: number; idle_seconds: number; members_refresh_seconds: number };

export type MessengerBootstrap = {
  me: string;
  members: MessengerMember[];
  rooms: MessengerRoom[];
  unread_total: number;
  cursor: number;
  polling: MessengerPolling;
};

export type MessengerSync = {
  cursor: number;
  reset: boolean;
  has_more: boolean;
  messages: MessengerMessage[];
  reads: MessengerReadState[];
  rooms: MessengerRoom[];
  removed_room_ids: string[];
  typing: MessengerTyping[];
  unread_total: number | null;
  members: MessengerMember[] | null;
};

export type MessengerAck = { ok: boolean };

// 요청
export type AttachmentUpload = { file_name: string; content_base64: string };
export type SendMessageRequest = {
  client_message_id: string;
  body: string;
  reply_to_id?: number | null;
  mention_keys?: string[];
  attachment?: AttachmentUpload | null;
};
export type EditMessageRequest = { body: string; mention_keys?: string[] };
export type PinRequest = { pinned: boolean };
export type ReactionRequest = { reaction: Reaction };
export type MarkReadRequest = { message_id: number };
export type CreateGroupRequest = { name: string; member_keys: string[] };
export type OpenDirectRequest = { member_key: string };
export type RenameRoomRequest = { name: string };
export type InviteMembersRequest = { member_keys: string[] };
export type RoomSettingsRequest = { pinned?: boolean; muted?: boolean };

/** 화면 표시용 이모지(값은 API 의 reaction 키). */
export const REACTION_EMOJI: Record<Reaction, string> = {
  heart: "❤️",
  thumbs_up: "👍",
  thumbs_down: "👎",
  laugh: "😂",
  exclamation: "❗",
  question: "❓",
};
export const REACTIONS = Object.keys(REACTION_EMOJI) as Reaction[];
export const MAX_BODY_LENGTH = 4000;
export const MAX_ROOM_NAME_LENGTH = 40;
/** 첨부파일 한 개 최대 크기(백엔드가 내용으로 다시 확인) */
export const MAX_ATTACHMENT_BYTES = 3 * 1024 * 1024;
export const MAX_SEARCH_LENGTH = 100;
/** 파일 고르기 창에 보일 형식(최종 판단은 백엔드가 파일 내용으로 함) */
export const ATTACHMENT_ACCEPT = ".png,.jpg,.jpeg,.gif,.webp,.pdf,.docx,.xlsx,.pptx,.zip,.txt,.md,.log,.csv";
