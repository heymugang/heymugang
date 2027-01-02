import { Flower2 } from "lucide-react";
import type { SajuChartResponse } from "@/lib/saju-chart-types";
import { ELEMENT_HANJA, ELEMENT_NAMES, ELEMENT_ORDER, STRENGTH_LABELS, YIN_YANG_LABELS, elementLabel, elementList } from "@/lib/saju-labels";
import { GOLD_TEXT, INK_TEXT, IVORY_TEXT, LAVENDER_TEXT, MUTED_TEXT, SERIF, elementStyle } from "@/lib/saju-theme";
import { FramedSection } from "./saju-ornaments";

// 신강·신약 구간 경계(docs/saju-analysis-rules.md 4장): 30 · 45 · 55 · 70
const STRENGTH_MARKS = [30, 45, 55, 70];

export function SajuElementPanel({ chart }: { chart: SajuChartResponse }) {
  const balance = chart.elements;
  const count = balance.character_count;
  return (
    <FramedSection
      id="saju-elements-title"
      icon={<Flower2 className="size-7" strokeWidth={1.4} />}
      title="나의 오행"
      description={
        <>
          사주 속 다섯 가지 기운의 균형이에요. <strong className="font-medium text-[#f7efdc]">가중 비율</strong>은 지장간과 태어난 달(월령)의 힘을
          반영한 값이고, <strong className="font-medium text-[#f7efdc]">실제 글자 수</strong>는 {count}글자를 보이는 그대로 센 값이에요.
        </>
      }
    >
      <div className="grid gap-6 xl:grid-cols-[1fr_15rem]">
        <div className="min-w-0">
          <p className={`text-xs ${MUTED_TEXT}`}>가중 비율</p>
          <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
            {ELEMENT_ORDER.map((element) => (
              <li key={element} className={`flex items-center gap-1.5 ${IVORY_TEXT}`}>
                <span aria-hidden="true" className={`size-2.5 rounded-full ${elementStyle(element).bar}`} />
                {ELEMENT_NAMES[element]} <span className="tabular-nums">{(balance.weighted.percentages[element] ?? 0).toFixed(1)}%</span>
              </li>
            ))}
          </ul>
          <div
            className="mt-3 flex h-10 overflow-hidden rounded-full border border-[#d9b45a]/40 bg-[#15102a]"
            role="img"
            aria-label={`가중 비율: ${ELEMENT_ORDER.map((e) => `${ELEMENT_NAMES[e]} ${(balance.weighted.percentages[e] ?? 0).toFixed(1)}%`).join(", ")}`}
          >
            {ELEMENT_ORDER.map((element) => {
              const percent = balance.weighted.percentages[element] ?? 0;
              if (percent <= 0) return null;
              return (
                <span
                  key={element}
                  className={`flex items-center justify-center border-r border-[#15102a]/40 text-xs font-semibold last:border-r-0 ${INK_TEXT} ${elementStyle(element).bar}`}
                  style={{ width: `${percent}%` }}
                >
                  {percent >= 7 ? `${percent.toFixed(1)}%` : ""}
                </span>
              );
            })}
          </div>

          <p className={`mt-6 text-xs ${MUTED_TEXT}`}>실제 글자 수 ({count}글자)</p>
          <ul className="mt-2 grid grid-cols-5 gap-2">
            {ELEMENT_ORDER.map((element) => {
              const style = elementStyle(element);
              const characters = balance.surface.weights[element] ?? 0;
              return (
                <li key={element} className="rounded-[5px] border border-[#d9b45a]/20 bg-[#15102a]/60 px-2 py-2.5 text-center">
                  <p className={`text-xs ${style.text}`}>{ELEMENT_NAMES[element]}</p>
                  <p className={`${SERIF} text-xl font-bold ${IVORY_TEXT}`}>
                    {characters}
                    <span className={`ml-0.5 text-xs font-normal ${MUTED_TEXT}`}>자</span>
                  </p>
                  <div aria-hidden="true" className="mt-1 flex justify-center gap-0.5">
                    {Array.from({ length: Math.max(characters, 0) }, (_, index) => (
                      <span key={index} className={`size-1.5 rounded-full ${style.bar}`} />
                    ))}
                  </div>
                </li>
              );
            })}
          </ul>
          <p className={`mt-4 text-xs break-keep ${MUTED_TEXT}`}>
            <span className={GOLD_TEXT}>요약</span> 가장 강한 기운 {elementList(balance.strongest)} · 가장 약한 기운 {elementList(balance.weakest)} · 글자로
            없는 오행 {elementList(balance.missing)}
            {count < 8 && " · 태어난 시간을 몰라 시주 두 글자는 빼고 계산했어요."}
          </p>
        </div>
        <DayMasterBadge chart={chart} />
      </div>
    </FramedSection>
  );
}

function DayMasterBadge({ chart }: { chart: SajuChartResponse }) {
  const master = chart.day_master;
  const style = elementStyle(master.element);
  const strength = chart.strength;
  return (
    <div className="relative rounded-[6px] border border-[#e3c272]/70 bg-[#e3c272]/[0.06] p-5 text-center shadow-[0_0_30px_-12px_rgba(227,194,114,0.6)]">
      <span aria-hidden="true" className="pointer-events-none absolute inset-[4px] rounded-[4px] border border-[#e3c272]/25" />
      <p className={`${SERIF} text-sm ${GOLD_TEXT}`}>나의 일간</p>
      <span
        className={`${SERIF} mx-auto mt-3 flex size-24 items-center justify-center rounded-full border-2 border-[#f3dfa6]/80 text-6xl font-bold shadow-[0_0_24px_-6px_rgba(227,194,114,0.8)] ${INK_TEXT} ${style.tile}`}
        aria-label={`일간 ${master.stem}(${master.stem_hanja}), ${elementLabel(master.element)}`}
      >
        {master.stem_hanja}
      </span>
      <p className={`${SERIF} mt-3 text-xl font-semibold ${IVORY_TEXT}`}>
        {master.stem}
        {ELEMENT_NAMES[master.element]}({master.stem_hanja}
        {ELEMENT_HANJA[master.element]})
      </p>
      <p className={`text-xs ${LAVENDER_TEXT}`}>
        {YIN_YANG_LABELS[master.yin_yang]}의 {elementLabel(master.element)}
      </p>

      <p className={`${SERIF} mt-4 text-lg font-semibold ${GOLD_TEXT}`}>{STRENGTH_LABELS[strength.level] ?? strength.level}</p>
      <div
        className="relative mt-2 h-2 rounded-full bg-linear-to-r from-[#716fbd]/80 via-[#c9b6ef]/50 to-[#d9b45a]/90"
        role="meter"
        aria-label="일간을 돕는 기운의 비율"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={strength.score}
      >
        {STRENGTH_MARKS.map((mark) => (
          <span key={mark} aria-hidden="true" className="absolute top-0 h-full w-px bg-[#15102a]/70" style={{ left: `${mark}%` }} />
        ))}
        <span
          aria-hidden="true"
          className="absolute top-1/2 size-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-[#15102a] bg-[#f7efdc] shadow-[0_0_10px_rgba(227,194,114,0.9)]"
          style={{ left: `${Math.min(100, Math.max(0, strength.score))}%` }}
        />
      </div>
      <div className="mt-1 flex justify-between text-[10px] text-[#a99cc9]">
        <span>신약</span>
        <span>중화</span>
        <span>신강</span>
      </div>
      <p className={`mt-2 text-[11px] ${MUTED_TEXT}`}>돕는 기운(비겁·인성) {strength.score.toFixed(1)}점 / 100</p>
      <ul className="mt-2 flex justify-center gap-1.5 text-[11px]">
        {[
          { label: "득령", value: strength.deuk_ryeong },
          { label: "득지", value: strength.deuk_ji },
          { label: "득세", value: strength.deuk_se },
        ].map((flag) => (
          <li
            key={flag.label}
            className={`rounded-full border px-2 py-0.5 ${flag.value ? "border-[#e3c272]/60 text-[#e3c272]" : "border-[#c9b6ef]/20 text-[#a99cc9]"}`}
          >
            {flag.label} {flag.value ? "○" : "×"}
          </li>
        ))}
      </ul>
    </div>
  );
}
