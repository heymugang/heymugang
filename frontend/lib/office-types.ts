// HEYMUGANG OFFICE 화면 타입

export type AgentStatus = "working" | "idle" | "error" | "done";

export type AgentId =
  | "architect"
  | "gamer"
  | "dba"
  | "developer"
  | "operator"
  | "publisher"
  | "devops"
  | "zero_trust"
  | "saju"
  | "ceo_mansu";

export type OfficeAgent = {
  id: AgentId;
  name: string;
  role: string;
  summary: string;
  status: AgentStatus;
  current_task: string;
  responsibilities: string[];
  skills: string[];
  /** true: 실제 AI 연동 전 임시(Mock) 데이터 */
  is_mock: boolean;
};

// /admin/mailbox API 계약: backend/contact/model/contact_model.py 의 Pydantic 모델과 필드명이 같아야 합니다.
export type DeliveryStatus = "pending" | "sent" | "failed";

export type MailboxListItem = {
  id: string;
  sender_email: string;
  subject: string;
  preview: string;
  received_at: string;
  is_read: boolean;
  delivery_status: DeliveryStatus;
  attachment_count: number;
};

export type MailboxList = {
  items: MailboxListItem[];
  unread_count: number;
};

export type MailboxUnreadCount = {
  unread_count: number;
};

export type MailboxAttachment = {
  id: string;
  file_name: string;
  content_type: string;
  size_bytes: number;
};

export type MailboxMessage = {
  id: string;
  sender_email: string;
  subject: string;
  message: string;
  received_at: string;
  is_read: boolean;
  delivery_status: DeliveryStatus;
  attachments: MailboxAttachment[];
};

export type MailboxReadRequest = {
  is_read: boolean;
};

export type MailboxReadResult = {
  id: string;
  is_read: boolean;
  unread_count: number;
};

export type MailboxAttachmentFile = {
  file_name: string;
  content_type: string;
  content_base64: string;
};
