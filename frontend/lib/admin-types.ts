// 관리자 통계·접속 및 활동 이력 API 계약: backend/spokes/admin/mail/use_cases/dtos/admin_model.py 의 Pydantic 모델과 필드명이 같아야 합니다.
// 사용자 식별 번호는 백엔드가 가명 처리한 값(actor_key)만 받습니다.
export type ActorType = "visitor" | "guest" | "member";
export type ServiceName = "home" | "titanic" | "saju" | "cctv" | "chat" | "feature" | "auth" | "admin" | "other";
export type ActivityType = "visit" | "page_view" | "service_use" | "login" | "signup" | "logout" | "guest_start";
export type ActivitySort = "newest" | "oldest";

export type ServiceUsage = {
  service: ServiceName;
  today_count: number;
  retained_count: number;
};

export type AdminStats = {
  email: string;
  today_visitors: number;
  total_members: number;
  today_total_visitors: number;
  today_member_visitors: number;
  today_guest_visitors: number;
  today_anonymous_visitors: number;
  service_usage: ServiceUsage[];
};

export type ActivityLogItem = {
  id: number;
  actor_type: ActorType;
  actor_key: string;
  service: ServiceName;
  activity_type: ActivityType;
  first_seen_at: string;
  occurred_at: string;
};

export type ActivityLogList = {
  items: ActivityLogItem[];
  total_count: number;
  limit: number;
  offset: number;
};

// 화면 표시용 한글 이름(표현 영역)
export const ACTOR_TYPE_LABELS: Record<ActorType, string> = {
  member: "회원",
  guest: "게스트",
  visitor: "비로그인 방문자",
};

export const SERVICE_LABELS: Record<ServiceName, string> = {
  home: "홈",
  titanic: "타이타닉 전략패턴",
  saju: "만수도령의 사주방",
  cctv: "서울시 CCTV",
  chat: "채팅",
  feature: "피처작업",
  auth: "로그인·인증",
  admin: "관리자",
  other: "기타",
};

export const ACTIVITY_TYPE_LABELS: Record<ActivityType, string> = {
  visit: "오늘 첫 접속",
  page_view: "화면 조회",
  service_use: "서비스 이용",
  login: "로그인",
  signup: "회원가입",
  logout: "로그아웃",
  guest_start: "게스트 시작",
};

const kstDateTime = new Intl.DateTimeFormat("ko-KR", {
  timeZone: "Asia/Seoul",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
});

/** 한국 시간(KST)으로 표시합니다. */
export function formatKst(value: string) {
  return kstDateTime.format(new Date(value));
}

/** 오늘 날짜(KST, YYYY-MM-DD) */
export function todayKst() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Seoul" }).format(new Date());
}
