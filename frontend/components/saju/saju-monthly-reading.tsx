"use client";

import { useState } from "react";
import { CalendarDays } from "lucide-react";
import type { SajuChartResponse, SajuReadingTone } from "@/lib/saju-chart-types";
import { formatKoreanDate } from "@/lib/saju-labels";
import { GOLD_TEXT, IVORY_TEXT, MUTED_TEXT, SERIF } from "@/lib/saju-theme";
import { FramedSection } from "./saju-ornaments";

const TONE_STYLE: Record<SajuReadingTone, { dot: string; label: string }> = {
  positive: { dot: "bg-[#e3c272]", label: "힘이 실리는 달" },
  neutral: { dot: "bg-[#c9b6ef]/70", label: "고른 달" },
  caution: { dot: "bg-[#c8716b]", label: "살펴 갈 달" },
};

/** 월별 운세: 월운 간지(계산값)와 규칙 기반 한 줄 풀이를 절기 기준 달마다 보여 줍니다. */
export function SajuMonthlyReading({ chart }: { chart: SajuChartResponse }) {
  const years = chart.monthly_luck.map((year) => year.saju_year);
  const initial = chart.current_saju_year && years.includes(chart.current_saju_year) ? chart.current_saju_year : years[0];
  const [selected, setSelected] = useState(initial);
  const year = chart.monthly_luck.find((item) => item.saju_year === selected);
  if (!year) return null;

  const texts = new Map(chart.reading.months.map((month) => [`${month.saju_year}-${month.order}`, month]));
  const now = new Date(`${chart.reference_date}T12:00:00+09:00`).getTime();
  return (
    <FramedSection
      id="saju-monthly-title"
      icon={<CalendarDays className="size-7" strokeWidth={1.4} />}
      title="월별 운세"
      description="사주의 달은 양력 1일이 아니라 절기(입춘·경칩…)에서 바뀌어요. 달마다 들어오는 기운과 원국의 관계로 풀이했어요."
      aside={
        <ul className="flex flex-wrap gap-x-3 gap-y-1 text-[11px]" aria-label="달 표시 안내">
          {Object.values(TONE_STYLE).map((tone) => (
            <li key={tone.label} className={`flex items-center gap-1.5 ${MUTED_TEXT}`}>
              <span aria-hidden="true" className={`size-2 rounded-full ${tone.dot}`} />
              {tone.label}
            </li>
          ))}
        </ul>
      }
    >
      <div role="tablist" aria-label="연도 선택" className="mb-4 flex gap-2">
        {years.map((item) => (
          <button
            key={item}
            type="button"
            role="tab"
            aria-selected={item === selected}
            onClick={() => setSelected(item)}
            className={`${SERIF} rounded-full border px-4 py-1.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-[#e3c272]/70 ${
              item === selected ? "border-[#e3c272] bg-[#e3c272]/20 text-[#f3dfa6]" : "border-[#d9b45a]/30 text-[#f7efdc]/80 hover:text-[#f3dfa6]"
            }`}
          >
            {item}년
          </button>
        ))}
      </div>
      <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {year.months.map((month) => {
          const reading = texts.get(`${month.saju_year}-${month.order}`);
          const current = new Date(month.starts_at).getTime() <= now && now < new Date(month.ends_at).getTime();
          const tone = TONE_STYLE[reading?.tone ?? "neutral"];
          return (
            <li
              key={month.order}
              className={`rounded-[6px] border p-4 ${current ? "border-[#e3c272]/80 bg-[#e3c272]/[0.07]" : "border-[#d9b45a]/20 bg-[#15102a]/60"}`}
            >
              <div className="flex items-center justify-between gap-2">
                <p className={`text-xs ${MUTED_TEXT}`}>
                  {month.jeol_name} · {formatKoreanDate(month.starts_at)}부터
                </p>
                <span className="flex items-center gap-1.5 text-[11px]">
                  {current && <span className={GOLD_TEXT}>이번 달</span>}
                  <span aria-label={tone.label} className={`size-2 rounded-full ${tone.dot}`} />
                </span>
              </div>
              {/* 한글 간지는 풀이 문장 첫머리에 있어 제목은 한자만 둡니다. */}
              <p className={`${SERIF} mt-1 text-xl font-semibold tracking-wider ${IVORY_TEXT}`} aria-label={`${month.luck.pillar.name}월`}>
                {month.luck.pillar.stem_hanja}
                {month.luck.pillar.branch_hanja}
              </p>
              <p className={`mt-1.5 text-sm leading-6 break-keep text-[#f7efdc]/85`}>{reading?.text}</p>
            </li>
          );
        })}
      </ol>
    </FramedSection>
  );
}
