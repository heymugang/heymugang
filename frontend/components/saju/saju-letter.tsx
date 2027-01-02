import { Mail, Sparkles } from "lucide-react";
import type { SajuChartResponse, SajuReading } from "@/lib/saju-chart-types";
import { LUCKY_BASIS_LABELS, elementLabel } from "@/lib/saju-labels";
import { GOLD_TEXT, IVORY_TEXT, MUTED_TEXT, SERIF, elementStyle } from "@/lib/saju-theme";
import { FramedSection, SajuFrame } from "./saju-ornaments";
import { Crescent, Mountains, PlumBranch, SealStamp } from "./saju-scenery";

/** 행운 정보: 도움 오행에 전통 오행 배속(색·방위·수·계절·맛)을 연결한 규칙 기반 데이터 */
export function SajuLuckyCard({ chart }: { chart: SajuChartResponse }) {
  const lucky = chart.lucky_info;
  const rows = [
    { label: "색", value: lucky.colors.join(" · ") },
    { label: "방위", value: lucky.directions.join(" · ") },
    { label: "숫자", value: lucky.numbers.join(" · ") },
    { label: "계절", value: lucky.seasons.join(" · ") },
    { label: "맛", value: lucky.tastes.join(" · ") },
  ];
  return (
    <FramedSection
      id="saju-lucky-title"
      icon={<Sparkles className="size-7" strokeWidth={1.4} />}
      title="행운의 기운"
      description={`${LUCKY_BASIS_LABELS[lucky.basis] ?? lucky.basis}으로 고른 도움 오행을 전통 오행 배속(색·방위·하도수·계절·맛)에 맞춰 정리했어요.`}
      aside={
        <div className="flex flex-wrap gap-2">
          {lucky.elements.map((element) => {
            const style = elementStyle(element);
            return (
              <span key={element} className={`${SERIF} rounded-full border px-4 py-1.5 text-base font-semibold ${style.text} ${style.bg} ${style.border}`}>
                {elementLabel(element)}
              </span>
            );
          })}
        </div>
      }
    >
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {rows.map((row) => (
          <div key={row.label} className="rounded-[5px] border border-[#d9b45a]/25 bg-[#15102a]/60 px-3 py-4 text-center">
            <dt className={`${SERIF} text-xs ${GOLD_TEXT}`}>{row.label}</dt>
            <dd className={`mt-1.5 text-sm font-medium break-keep ${IVORY_TEXT}`}>{row.value || "-"}</dd>
          </div>
        ))}
      </dl>
    </FramedSection>
  );
}

/** 만수도령의 편지(레퍼런스의 양피지 영역): 백엔드 규칙 기반 편지(reading.letter). 이름은 화면에서만 붙입니다. */
export function SajuLetter({ name, letter }: { name: string; letter: SajuReading["letter"] }) {
  return (
    <SajuFrame as="section" tone="ivory" labelledBy="saju-letter-title" className="overflow-hidden">
      <Mountains tone="ivory" className="absolute inset-x-0 bottom-0 h-24 w-full opacity-60" />
      <Crescent className="absolute top-5 right-8 size-12 opacity-80" />
      <PlumBranch className="absolute -bottom-1 -left-2 w-40 opacity-80" />
      <div className="relative grid gap-6 px-6 pt-8 pb-14 sm:px-10 md:grid-cols-[15rem_1px_1fr] md:gap-8">
        <div>
          <div className="flex items-center gap-3">
            <Mail className="size-7 text-[#8a6a2a]" strokeWidth={1.4} aria-hidden="true" />
            <h2 id="saju-letter-title" className={`${SERIF} text-2xl font-semibold text-[#2a1f3d]`}>
              만수도령의 편지
            </h2>
          </div>
          <p className="mt-3 text-sm break-keep text-[#6b5a7f]">지금, 만수도령이 그대에게 전하는 작은 이야기예요.</p>
        </div>
        <span aria-hidden="true" className="hidden bg-linear-to-b from-transparent via-[#b8923e]/50 to-transparent md:block" />
        <div className={`${SERIF} text-base leading-8 break-keep text-[#3b2c5a]`}>
          <p className="font-semibold">{name ? `${name}님께,` : "그대에게,"}</p>
          {letter.paragraphs.map((paragraph) => (
            <p key={paragraph} className="mt-3">
              {paragraph}
            </p>
          ))}
          <p className="mt-4">{letter.closing}</p>
          <div className="mt-5 flex justify-end">
            <SealStamp />
          </div>
        </div>
      </div>
    </SajuFrame>
  );
}

export function SajuFootnote({ chart }: { chart: SajuChartResponse }) {
  return (
    <p className={`mx-auto max-w-3xl text-center text-xs leading-relaxed break-keep ${MUTED_TEXT}`}>
      이 화면의 간지·오행·용신·대운 값은 헤이무강이 문서로 정한 계산 기준(만세력 {chart.engine_version} · 분석 {chart.analysis_version})에 따른
      실제 계산 결과예요. 풀이 문장은 헤이무강이 직접 쓴 문구를 <span className={GOLD_TEXT}>명리 규칙에 따라 계산 결과와 짝지어</span> 만든 참고용
      해석이며(풀이 {chart.reading.reading_version}), 미래를 단정하지 않아요. 입력한 정보와 결과는 저장하지 않으며, 새로고침하면 사라져요.
    </p>
  );
}
