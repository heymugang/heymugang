"use client";

import { useState } from "react";
import { Mountain } from "lucide-react";
import type { SajuAgeBand, SajuChartResponse, SajuPillar } from "@/lib/saju-chart-types";
import { ELEMENT_NAMES, ELEMENT_ORDER, TIMELINE_LABELS } from "@/lib/saju-labels";
import { GOLD_TEXT, IVORY_TEXT, LAVENDER_TEXT, MUTED_TEXT, SERIF, elementStyle } from "@/lib/saju-theme";
import { PillarHanja } from "./saju-hanja";
import { CloudMark, FramedSection } from "./saju-ornaments";

export function SajuLifeTimeline({ chart }: { chart: SajuChartResponse }) {
  const bands = chart.age_bands;
  const initial = bands.find((band) => band.timeline === "current")?.decade ?? bands[0]?.decade ?? 10;
  const [selected, setSelected] = useState(initial);
  const band = bands.find((item) => item.decade === selected) ?? bands[0];

  // 대운 순번 → 간지(0 은 대운 시작 전, 월주가 주관)
  const monthPillar = chart.pillars.find((detail) => detail.key === "month")?.pillar;
  const pillarOf = (order: number): SajuPillar | undefined =>
    order === 0 ? monthPillar : chart.major_luck.cycles.find((cycle) => cycle.order === order)?.luck.pillar;

  if (!band) return null;
  const dominant = band.coverage_complete ? pillarOf(band.dominant_cycle_order) : undefined;
  return (
    <FramedSection
      id="saju-timeline-title"
      icon={<Mountain className="size-7" strokeWidth={1.4} />}
      title="나의 인생 흐름"
      description="10대부터 90대까지, 연령대를 고르면 그 시기를 주관하는 대운(10년 운)과 기운의 흐름을 볼 수 있어요. 나이는 만 나이예요."
    >
      <p className={`mb-2 text-right text-[11px] sm:hidden ${MUTED_TEXT}`}>옆으로 밀어 다른 연령대를 볼 수 있어요 →</p>
      <div className="-mx-1 overflow-x-auto px-1 pb-1">
        <div role="tablist" aria-label="연령대 선택" className="relative grid min-w-[36rem] grid-cols-9">
          <span aria-hidden="true" className="absolute top-[3.05rem] right-[5.5%] left-[5.5%] h-px bg-[#d9b45a]/60" />
          {bands.map((item) => {
            const active = item.decade === band.decade;
            return (
              <button
                key={item.decade}
                type="button"
                role="tab"
                aria-selected={active}
                aria-controls="saju-timeline-panel"
                onClick={() => setSelected(item.decade)}
                className="group relative flex flex-col items-center gap-3 rounded-md py-1 outline-none focus-visible:ring-2 focus-visible:ring-[#e3c272]/70"
              >
                <span
                  className={`${SERIF} rounded-full border px-3 py-1 text-sm transition-colors ${
                    active
                      ? "border-[#e3c272] bg-[#e3c272]/20 font-semibold text-[#f3dfa6]"
                      : "border-transparent text-[#f7efdc]/85 group-hover:text-[#f3dfa6]"
                  }`}
                >
                  {item.decade}대
                </span>
                <span
                  aria-hidden="true"
                  className={`relative size-3.5 rounded-full border-2 ${
                    active
                      ? "border-[#f3dfa6] bg-[#e3c272] shadow-[0_0_14px_rgba(227,194,114,1)]"
                      : "border-[#d9b45a]/80 bg-[#15102a]"
                  }`}
                />
                <span className={`text-[11px] ${item.timeline === "current" ? GOLD_TEXT : "text-transparent"}`}>지금</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* 레퍼런스의 요약 한 줄: 계산값만 씁니다. */}
      <p className="mt-2 flex flex-wrap items-center justify-center gap-x-2 gap-y-1 rounded-full border border-[#d9b45a]/40 bg-[#15102a]/70 px-4 py-2 text-center text-sm">
        <CloudMark className="h-3 w-8 text-[#e3c272]" />
        <span className={IVORY_TEXT}>
          {band.decade}대 (만 {band.age_from}~{band.age_to}세)
        </span>
        {dominant ? (
          <span className={LAVENDER_TEXT}>
            · 주된 대운 {band.dominant_cycle_order === 0 ? "대운 전(월주)" : `${dominant.name}(${dominant.stem_hanja}${dominant.branch_hanja})`}
          </span>
        ) : (
          <span className="text-amber-100">· 일부 기간이 대운 계산 범위 밖</span>
        )}
        {TIMELINE_LABELS[band.timeline] && <span className={GOLD_TEXT}>· {TIMELINE_LABELS[band.timeline]}</span>}
      </p>

      <AgeBandDetail band={band} dominant={dominant} lines={chart.reading.age_bands.find((item) => item.decade === band.decade)?.lines ?? []} />
    </FramedSection>
  );
}

function AgeBandDetail({ band, dominant, lines }: { band: SajuAgeBand; dominant: SajuPillar | undefined; lines: string[] }) {
  return (
    <>
      {/* 만수도령의 3줄 풀이(대운 계산 범위가 부족한 연령대는 백엔드가 문장을 만들지 않습니다) */}
      {band.coverage_complete && lines.length > 0 && (
        <ol className="mt-5 grid gap-2 rounded-[6px] border border-[#e3c272]/40 bg-[#e3c272]/[0.05] p-5">
          {lines.map((line, index) => (
            <li key={line} className="flex gap-3 text-sm leading-7 break-keep text-[#f7efdc]">
              <span aria-hidden="true" className={`${SERIF} shrink-0 text-[#e3c272]`}>
                {["一", "二", "三"][index] ?? "·"}
              </span>
              {line}
            </li>
          ))}
        </ol>
      )}
    <div
      id="saju-timeline-panel"
      role="tabpanel"
      aria-label={`${band.decade}대`}
      className="mt-5 grid gap-5 rounded-[6px] border border-[#d9b45a]/20 bg-[#15102a]/60 p-5 md:grid-cols-[1.1fr_1fr_1fr]"
    >
      <div>
        <p className={`text-xs ${MUTED_TEXT}`}>
          {band.date_from} ~ {band.date_to}
        </p>
        {band.coverage_complete ? (
          <>
            <p className={`mt-3 text-xs ${MUTED_TEXT}`}>이 시기를 주관하는 대운</p>
            <div className="mt-2 flex items-center gap-4">
              {dominant && (
                <span className="rounded-[5px] border border-[#d9b45a]/40 px-3 py-2">
                  <PillarHanja pillar={dominant} size="md" />
                </span>
              )}
              <ul className={`grid gap-1 text-sm ${IVORY_TEXT}`}>
                {band.major_luck_overlaps.map((overlap) => (
                  <li key={overlap.order}>
                    {overlap.order === 0 ? "대운 시작 전(월주)" : `${overlap.pillar_name} 대운`}
                    <span className={`ml-1.5 text-xs ${MUTED_TEXT}`}>{overlap.overlap_years.toFixed(1)}년</span>
                  </li>
                ))}
              </ul>
            </div>
          </>
        ) : (
          <p role="status" className="mt-3 rounded-lg border border-amber-300/30 bg-amber-300/10 px-3 py-2 text-sm text-amber-100">
            이 연령대의 일부 기간이 대운 계산 범위 밖이라 값을 표시하지 않았어요.
          </p>
        )}
      </div>

      {band.coverage_complete && (
        <div>
          <p className={`text-xs ${MUTED_TEXT}`}>대운 글자의 오행 (겹친 햇수)</p>
          <ul className="mt-2 grid gap-1.5">
            {ELEMENT_ORDER.map((element) => {
              const years = band.element_weights[element] ?? 0;
              return (
                <li key={element} className="grid grid-cols-[1.5rem_1fr_2.5rem] items-center gap-2 text-xs">
                  <span className={elementStyle(element).text}>{ELEMENT_NAMES[element]}</span>
                  <span className="h-1.5 overflow-hidden rounded-full bg-[#c9b6ef]/10">
                    {/* 대운 두 글자 × 10년 = 20 이 최댓값입니다. */}
                    <span className={`block h-full rounded-full ${elementStyle(element).bar}`} style={{ width: `${(years / 20) * 100}%` }} />
                  </span>
                  <span className={`text-right tabular-nums ${LAVENDER_TEXT}`}>{years.toFixed(1)}</span>
                </li>
              );
            })}
          </ul>
          <p className={`mt-3 text-xs ${MUTED_TEXT}`}>
            도움 오행 기운 <span className={GOLD_TEXT}>{band.favorable_years.toFixed(1)}년</span> · 주의 오행 기운{" "}
            <span className={LAVENDER_TEXT}>{band.caution_years.toFixed(1)}년</span> (10년 중)
          </p>
        </div>
      )}

      <div className="flex flex-col">
        <p className={`text-xs ${MUTED_TEXT}`}>해마다 바뀌는 세운</p>
        <ul className="mt-2 flex flex-wrap gap-1.5">
          {Object.entries(band.annual_pillars).map(([year, name]) => (
            <li key={year} className="rounded-md bg-[#c9b6ef]/8 px-2 py-0.5 text-[11px] text-[#c9b6ef]">
              {year} {name}
            </li>
          ))}
        </ul>
      </div>
    </div>
    </>
  );
}
