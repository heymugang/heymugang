"use client";

import { useEffect, useRef, useState, type ClipboardEvent, type FocusEvent, type KeyboardEvent } from "react";
import { CalendarDays } from "lucide-react";
import {
  BIRTH_DATE_SEGMENTS,
  EMPTY_BIRTH_DATE,
  MIN_BIRTH_DATE,
  applySegmentInput,
  fillDigits,
  parsePastedDate,
  partsFromIso,
  todayIso,
  validateBirthDate,
  type BirthCalendar,
  type BirthDateParts,
  type BirthDateSegment,
} from "@/lib/birth-date";

type BirthDateInputProps = {
  /** 첫 칸(연도) id. 레이블의 htmlFor 와 같아야 합니다. */
  id: string;
  /** 제출되는 YYYY-MM-DD 값의 이름 */
  name: string;
  labelId: string;
  className?: string;
  /** 음력이면 날짜 범위를 음력 기준(최대 30일)으로 검사합니다. 기본값은 양력입니다. */
  calendar?: BirthCalendar;
};

const SEGMENT_META: Record<
  BirthDateSegment,
  { label: string; placeholder: string; autoComplete: string; width: string }
> = {
  year: { label: "출생 연도 4자리", placeholder: "YYYY", autoComplete: "bday-year", width: "w-[4.5ch]" },
  month: { label: "출생 월 2자리", placeholder: "MM", autoComplete: "bday-month", width: "w-[3ch]" },
  day: { label: "출생 일 2자리", placeholder: "DD", autoComplete: "bday-day", width: "w-[3ch]" },
};

/** 연·월·일 분할 생년월일 입력. 칸이 차면 다음 칸으로 넘어가고, 달력 버튼으로 기본 날짜 선택기도 열 수 있습니다. */
export function BirthDateInput({ id, name, labelId, className, calendar = "solar" }: BirthDateInputProps) {
  const [parts, setParts] = useState<BirthDateParts>(EMPTY_BIRTH_DATE);
  const [touched, setTouched] = useState(false);
  const segmentRefs = useRef<Record<BirthDateSegment, HTMLInputElement | null>>({ year: null, month: null, day: null });
  const pickerRef = useRef<HTMLInputElement>(null);
  const errorId = `${id}-error`;

  const validation = validateBirthDate(parts, todayIso(), calendar);
  const iso = validation.kind === "ok" ? validation.iso : "";
  const errorField = validation.kind === "ok" ? null : validation.field;
  const errorMessage = validation.kind === "ok" ? "" : validation.message;
  // 범위 오류(13월, 2월 30일 등)는 바로, 미완성은 칸을 벗어나거나 제출할 때 보여 줍니다.
  const shownError =
    validation.kind === "invalid" || (validation.kind === "incomplete" && touched) ? validation.message : "";

  // 브라우저 기본 검증으로 잘못된 날짜의 제출을 막고, 해당 칸에 안내를 띄웁니다.
  useEffect(() => {
    for (const segment of BIRTH_DATE_SEGMENTS) {
      segmentRefs.current[segment]?.setCustomValidity(errorField === segment ? errorMessage : "");
    }
  }, [errorField, errorMessage]);

  function focusSegment(segment: BirthDateSegment, caret: "select" | "end") {
    requestAnimationFrame(() => {
      const input = segmentRefs.current[segment];
      if (!input) return;
      input.focus();
      if (caret === "select") input.select();
      else input.setSelectionRange(input.value.length, input.value.length);
    });
  }

  // 모두 지우고 다시 입력할 때는 미완성 안내를 숨깁니다(제출하면 다시 표시).
  function updateParts(next: BirthDateParts) {
    setParts(next);
    if (!next.year && !next.month && !next.day) setTouched(false);
  }

  function handleChange(segment: BirthDateSegment, raw: string) {
    const result = applySegmentInput(parts, segment, raw);
    updateParts(result.parts);
    if (result.focus !== segment) focusSegment(result.focus, "select");
  }

  function handleKeyDown(segment: BirthDateSegment, event: KeyboardEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    const index = BIRTH_DATE_SEGMENTS.indexOf(segment);
    const previous = BIRTH_DATE_SEGMENTS[index - 1];
    const next = BIRTH_DATE_SEGMENTS[index + 1];
    const caretAtStart = input.selectionStart === 0 && input.selectionEnd === 0;
    const caretAtEnd = input.selectionStart === input.value.length && input.selectionEnd === input.value.length;

    // 빈 칸(또는 맨 앞)에서 Backspace: 앞 칸으로 돌아가 마지막 숫자를 지웁니다.
    if (event.key === "Backspace" && previous && caretAtStart) {
      event.preventDefault();
      updateParts({ ...parts, [previous]: parts[previous].slice(0, -1) });
      focusSegment(previous, "end");
    } else if (event.key === "ArrowLeft" && previous && caretAtStart) {
      event.preventDefault();
      focusSegment(previous, "end");
    } else if (event.key === "ArrowRight" && next && caretAtEnd) {
      event.preventDefault();
      focusSegment(next, "end");
    } else if ((event.key === "-" || event.key === "/" || event.key === ".") && next) {
      event.preventDefault();
      focusSegment(next, "select");
    }
  }

  function handlePaste(segment: BirthDateSegment, event: ClipboardEvent<HTMLInputElement>) {
    event.preventDefault();
    const text = event.clipboardData.getData("text");
    const full = parsePastedDate(text);
    if (full) {
      setParts(full);
      setTouched(true);
      focusSegment("day", "end");
      return;
    }
    const digits = text.replace(/\D/g, "");
    if (!digits) return;
    const result = fillDigits(parts, segment, digits);
    setParts(result.parts);
    focusSegment(result.focus, "end");
  }

  function handleGroupBlur(event: FocusEvent<HTMLDivElement>) {
    const nextTarget = event.relatedTarget;
    if (nextTarget instanceof Node && event.currentTarget.contains(nextTarget)) return;
    if (parts.year || parts.month || parts.day) setTouched(true);
  }

  function openPicker() {
    const picker = pickerRef.current;
    if (!picker) return;
    picker.min = MIN_BIRTH_DATE;
    picker.max = todayIso();
    picker.value = iso;
    try {
      picker.showPicker();
    } catch {
      // showPicker 를 지원하지 않는 브라우저: 숨은 날짜 입력에 포커스해 기본 선택기를 엽니다.
      picker.focus();
      picker.click();
    }
  }

  function handlePickerChange(value: string) {
    const picked = partsFromIso(value);
    if (!picked) return;
    setParts(picked);
    setTouched(true);
    focusSegment("day", "end");
  }

  return (
    <div className="grid gap-1.5">
      <div
        role="group"
        aria-labelledby={labelId}
        onBlur={handleGroupBlur}
        className={`relative flex items-center ${className ?? ""}`}
      >
        {BIRTH_DATE_SEGMENTS.map((segment, index) => {
          const meta = SEGMENT_META[segment];
          return (
            <span key={segment} className="flex items-center">
              {index > 0 && (
                <span aria-hidden="true" className="px-1 text-muted-foreground/70">
                  /
                </span>
              )}
              <input
                ref={(element) => {
                  segmentRefs.current[segment] = element;
                }}
                id={segment === "year" ? id : undefined}
                type="text"
                inputMode="numeric"
                pattern="[0-9]*"
                enterKeyHint={segment === "day" ? "done" : "next"}
                autoComplete={meta.autoComplete}
                aria-label={meta.label}
                aria-invalid={shownError !== "" && errorField === segment}
                aria-describedby={shownError ? errorId : undefined}
                placeholder={meta.placeholder}
                value={parts[segment]}
                onChange={(event) => handleChange(segment, event.target.value)}
                onKeyDown={(event) => handleKeyDown(segment, event)}
                onPaste={(event) => handlePaste(segment, event)}
                onFocus={(event) => event.currentTarget.select()}
                onInvalid={() => setTouched(true)}
                className={`${meta.width} min-w-0 bg-transparent text-center tabular-nums outline-none placeholder:text-muted-foreground/60`}
              />
            </span>
          );
        })}
        {/* 달력 선택기는 양력 날짜만 고를 수 있어 음력 입력에서는 숨깁니다. */}
        {calendar === "solar" && (
          <button
            type="button"
            onClick={openPicker}
            aria-label="달력에서 생년월일 선택"
            className="ml-auto flex size-7 shrink-0 items-center justify-center rounded-md text-violet-500 transition-colors outline-none hover:bg-violet-500/10 focus-visible:ring-2 focus-visible:ring-violet-400/50 dark:text-violet-300"
          >
            <CalendarDays className="size-4" aria-hidden="true" />
          </button>
        )}
        {/* 달력 선택용 기본 날짜 입력(화면에는 보이지 않음). 제출 값은 아래 hidden 입력이 담당합니다. */}
        <input
          ref={pickerRef}
          type="date"
          tabIndex={-1}
          aria-hidden="true"
          onChange={(event) => handlePickerChange(event.target.value)}
          className="pointer-events-none absolute right-0 bottom-0 size-px opacity-0"
        />
        <input type="hidden" name={name} value={iso} />
      </div>
      <p id={errorId} aria-live="polite" className="text-xs text-red-600 empty:hidden dark:text-red-300">
        {shownError}
      </p>
    </div>
  );
}
