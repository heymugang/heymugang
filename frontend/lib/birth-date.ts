// 만수도령의 사주방 생년월일(연·월·일 분할 입력) 계산 로직. 화면 상태와 분리해 둔 순수 함수입니다.

export type BirthDateSegment = "year" | "month" | "day";
export type BirthDateParts = Record<BirthDateSegment, string>;

export const BIRTH_DATE_SEGMENTS: BirthDateSegment[] = ["year", "month", "day"];
export const SEGMENT_LENGTH: Record<BirthDateSegment, number> = { year: 4, month: 2, day: 2 };
export const EMPTY_BIRTH_DATE: BirthDateParts = { year: "", month: "", day: "" };
export const MIN_BIRTH_YEAR = 1900;
export const MIN_BIRTH_DATE = `${MIN_BIRTH_YEAR}-01-01`;

export type BirthDateValidation =
  | { kind: "ok"; iso: string }
  | { kind: "incomplete"; field: BirthDateSegment; message: string }
  | { kind: "invalid"; field: BirthDateSegment; message: string };

function pad2(value: number) {
  return String(value).padStart(2, "0");
}

export function daysInMonth(year: number, month: number) {
  return new Date(year, month, 0).getDate();
}

export function todayIso(now = new Date()) {
  return `${now.getFullYear()}-${pad2(now.getMonth() + 1)}-${pad2(now.getDate())}`;
}

/** 입력 달력. 음력은 한 달이 최대 30일이며, 해당 음력 달의 실제 일수·윤달 여부는 백엔드가 확인합니다. */
export type BirthCalendar = "solar" | "lunar";
export const LUNAR_MAX_DAY = 30;

export function validateBirthDate(
  parts: BirthDateParts,
  today = todayIso(),
  calendar: BirthCalendar = "solar",
): BirthDateValidation {
  if (parts.month.length === 2) {
    const month = Number(parts.month);
    if (month < 1 || month > 12) {
      return { kind: "invalid", field: "month", message: "월은 01~12 사이로 입력해 주세요." };
    }
  }
  if (parts.day.length === 2) {
    const day = Number(parts.day);
    if (day < 1 || day > 31) {
      return { kind: "invalid", field: "day", message: "일은 01~31 사이로 입력해 주세요." };
    }
  }

  const missing = BIRTH_DATE_SEGMENTS.find((segment) => parts[segment].length !== SEGMENT_LENGTH[segment]);
  if (missing) {
    return { kind: "incomplete", field: missing, message: "생년월일 8자리를 모두 입력해 주세요." };
  }

  const year = Number(parts.year);
  const month = Number(parts.month);
  const day = Number(parts.day);
  if (year < MIN_BIRTH_YEAR) {
    return { kind: "invalid", field: "year", message: `${MIN_BIRTH_YEAR}년 이후 날짜를 입력해 주세요.` };
  }
  if (calendar === "lunar") {
    if (day > LUNAR_MAX_DAY) {
      return { kind: "invalid", field: "day", message: `음력 날짜는 ${LUNAR_MAX_DAY}일까지 있어요.` };
    }
  } else {
    const lastDay = daysInMonth(year, month);
    if (day > lastDay) {
      return { kind: "invalid", field: "day", message: `${year}년 ${month}월은 ${lastDay}일까지 있어요.` };
    }
  }

  const iso = `${parts.year}-${parts.month}-${parts.day}`;
  if (iso > today) {
    return { kind: "invalid", field: "year", message: "미래 날짜는 입력할 수 없어요." };
  }
  return { kind: "ok", iso };
}

/** start 칸부터 숫자를 차례로 채웁니다(빠른 연속 입력·넘치는 입력 분배). 다음에 포커스할 칸을 함께 돌려줍니다. */
export function fillDigits(parts: BirthDateParts, start: BirthDateSegment, digits: string) {
  const next = { ...parts };
  let index = BIRTH_DATE_SEGMENTS.indexOf(start);
  let rest = digits;
  let focus: BirthDateSegment = start;

  while (index < BIRTH_DATE_SEGMENTS.length) {
    const segment = BIRTH_DATE_SEGMENTS[index];
    const length = SEGMENT_LENGTH[segment];
    next[segment] = rest.slice(0, length);
    rest = rest.slice(length);
    focus = segment;
    if (next[segment].length < length) break;
    if (index < BIRTH_DATE_SEGMENTS.length - 1) focus = BIRTH_DATE_SEGMENTS[index + 1];
    if (!rest) break;
    index += 1;
  }
  return { parts: next, focus };
}

/**
 * 한 칸에 입력된 값을 처리합니다. 숫자만 남기고, 칸이 차면 다음 칸으로 넘깁니다.
 * 월 첫 자리가 2~9, 일 첫 자리가 4~9 이면 두 자리가 될 수 없으므로 0을 붙여 바로 넘깁니다.
 */
export function applySegmentInput(parts: BirthDateParts, segment: BirthDateSegment, raw: string) {
  const digits = raw.replace(/\D/g, "");
  const length = SEGMENT_LENGTH[segment];
  if (digits.length > length) return fillDigits(parts, segment, digits);

  const smartPad =
    digits.length === 1 &&
    ((segment === "month" && Number(digits) >= 2) || (segment === "day" && Number(digits) >= 4));
  const value = smartPad ? `0${digits}` : digits;
  const next = { ...parts, [segment]: value };
  const index = BIRTH_DATE_SEGMENTS.indexOf(segment);
  const full = value.length === length;
  const focus = full && index < BIRTH_DATE_SEGMENTS.length - 1 ? BIRTH_DATE_SEGMENTS[index + 1] : segment;
  return { parts: next, focus, advanced: focus !== segment };
}

/** 붙여넣은 글자를 해석합니다. 1990-01-01, 1990.1.1, 1990년 1월 1일, 19900101 형식은 전체 날짜로 채웁니다. */
export function parsePastedDate(text: string): BirthDateParts | null {
  const separated = text.trim().match(/^(\d{4})\D+(\d{1,2})\D+(\d{1,2})\D*$/);
  if (separated) {
    return { year: separated[1], month: separated[2].padStart(2, "0"), day: separated[3].padStart(2, "0") };
  }
  const digits = text.replace(/\D/g, "");
  if (digits.length === 8) {
    return { year: digits.slice(0, 4), month: digits.slice(4, 6), day: digits.slice(6, 8) };
  }
  return null;
}

export function partsFromIso(iso: string): BirthDateParts | null {
  const match = iso.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  return match ? { year: match[1], month: match[2], day: match[3] } : null;
}
