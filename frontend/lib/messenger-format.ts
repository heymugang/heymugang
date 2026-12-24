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

export function formatBytes(size: number): string {
  if (size < 1024) return `${size}B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(size < 10 * 1024 ? 1 : 0)}KB`;
  return `${(size / (1024 * 1024)).toFixed(1)}MB`;
}

/** 검색어·멘션 강조용으로 글을 나눕니다(대소문자 무시). */
export function splitByTokens(text: string, tokens: string[]): { text: string; match: boolean }[] {
  const wanted = [...new Set(tokens.filter(Boolean))].sort((a, b) => b.length - a.length);
  if (!wanted.length) return [{ text, match: false }];
  const lower = text.toLowerCase();
  const parts: { text: string; match: boolean }[] = [];
  let start = 0;
  let index = 0;
  while (index < text.length) {
    const hit = wanted.find((token) => lower.startsWith(token.toLowerCase(), index));
    if (hit) {
      if (index > start) parts.push({ text: text.slice(start, index), match: false });
      parts.push({ text: text.slice(index, index + hit.length), match: true });
      index += hit.length;
      start = index;
    } else {
      index += 1;
    }
  }
  if (start < text.length) parts.push({ text: text.slice(start), match: false });
  return parts;
}
