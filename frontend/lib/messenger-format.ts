// 메신저 화면 표시용 포맷(데이터 가공 없이 날짜·시간 문자열만 만듭니다).

const timeFormat = new Intl.DateTimeFormat("ko-KR", { hour: "numeric", minute: "2-digit" });
const dayFormat = new Intl.DateTimeFormat("ko-KR", { month: "long", day: "numeric", weekday: "short" });
const shortDayFormat = new Intl.DateTimeFormat("ko-KR", { month: "numeric", day: "numeric" });

export function formatTime(iso: string): string {
  return timeFormat.format(new Date(iso));
}

export function formatDay(iso: string): string {
  return dayFormat.format(new Date(iso));
}

export function dayKey(iso: string): string {
  const date = new Date(iso);
  return `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
}

/** 방 목록의 마지막 대화 시각: 오늘이면 시각, 아니면 날짜 */
export function formatListTime(iso: string): string {
  return dayKey(iso) === dayKey(new Date().toISOString()) ? formatTime(iso) : shortDayFormat.format(new Date(iso));
}

export function formatBadge(count: number): string {
  return count > 99 ? "99+" : String(count);
}
