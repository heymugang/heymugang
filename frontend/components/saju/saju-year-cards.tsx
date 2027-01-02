import type { ReactNode } from "react";
import { CircleAlert, Flower } from "lucide-react";
import type { SajuAnnualLuck, SajuChartResponse, SajuReading } from "@/lib/saju-chart-types";
import { ROLE_LABELS, elementLabel, formatKoreanDate, positionList } from "@/lib/saju-labels";
import { GOLD_TEXT, IVORY_TEXT, LAVENDER_TEXT, MUTED_TEXT, SERIF } from "@/lib/saju-theme";
import { PillarHanja } from "./saju-hanja";
import { CloudMark, SajuFrame } from "./saju-ornaments";
import { Crescent, PlumBranch } from "./saju-scenery";

export function SajuYearCards({ chart }: { chart: SajuChartResponse }) {
  if (chart.annual_luck.length === 0) return null;
  return (
    <section aria-label="올해와 내년의 운세" className="grid gap-5 md:grid-cols-2">
      {chart.annual_luck.map((annual, index) => (
        <YearCard
          key={annual.year}
          annual={annual}
          reading={chart.reading.years.find((item) => item.year === annual.year)}
          label={index === 0 ? "올해" : "내년"}
          decoration={index === 0 ? "moon" : "plum"}
        />
      ))}
    </section>
  );
}

type YearReading = SajuReading["years"][number];

function YearCard({
  annual,
  reading,
  label,
  decoration,
}: {
  annual: SajuAnnualLuck;
  reading: YearReading | undefined;
  label: string;
  decoration: "moon" | "plum";
}) {
  const luck = annual.luck;
  const titleId = `saju-year-${annual.year}`;
  return (
    <SajuFrame as="article" labelledBy={titleId} className="flex flex-col overflow-hidden px-5 pt-6 pb-5 sm:px-7">
      {decoration === "moon" ? (
        <Crescent className="absolute top-4 right-6 size-14 opacity-90" />
      ) : (
        <PlumBranch flip className="absolute top-2 right-3 w-36 opacity-80" />
      )}
      <div className="relative flex items-center gap-3">
        <CloudMark className="h-3.5 w-10 text-[#e3c272]" />
        <h2 id={titleId} className={`${SERIF} text-xl font-semibold sm:text-2xl ${IVORY_TEXT}`}>
          {annual.year}년 {label} 운세
        </h2>
      </div>
      <p className={`relative mt-1.5 text-sm ${LAVENDER_TEXT}`}>
        {luck.pillar.name}({luck.pillar.stem_hanja}
        {luck.pillar.branch_hanja})년 · 생일이 지나면 만 {annual.age}세
      </p>

      {reading && <p className="relative mt-4 text-sm leading-7 break-keep text-[#f7efdc]/90">{reading.summary}</p>}

      {/* 레퍼런스의 아이보리 안쪽 판: 규칙 기반 풀이의 좋은 소식·조심할 점 */}
      {reading && (
        <div className="relative mt-4 grid gap-3 rounded-[6px] border border-[#d9b45a]/60 bg-linear-to-b from-[#fbf5e8] to-[#f0e4ca] p-4 text-[#2a1f3d] sm:p-5">
          <ReadingRow icon={<Flower className="size-4" aria-hidden="true" />} label="좋은 소식" items={reading.good_news} />
          <span aria-hidden="true" className="h-px bg-[#b8923e]/25" />
          <ReadingRow icon={<CircleAlert className="size-4" aria-hidden="true" />} label="조심할 점" items={reading.cautions} />
        </div>
      )}

      <dl className="mt-5 grid grid-cols-[auto_1fr] items-center gap-x-5 gap-y-3 text-sm">
        <dt className="row-span-3">
          <span className="sr-only">세운 간지</span>
          <span className="flex rounded-[5px] border border-[#d9b45a]/40 bg-[#15102a]/70 px-3 py-2">
            <PillarHanja pillar={luck.pillar} size="md" />
          </span>
        </dt>
        <dd className={IVORY_TEXT}>
          <span className={`mr-2 text-xs ${MUTED_TEXT}`}>십성</span>
          {luck.stem_ten_god.name} · {luck.branch_ten_god.name}
          <span className={`mx-2 text-xs ${MUTED_TEXT}`}>십이운성</span>
          {luck.twelve_stage}
        </dd>
        <dd className={IVORY_TEXT}>
          <span className={`mr-2 text-xs ${MUTED_TEXT}`}>오행</span>
          {elementLabel(luck.pillar.stem_element)}
          {ROLE_LABELS[luck.element_roles.stem] && <span className={`ml-1 text-xs ${GOLD_TEXT}`}>{ROLE_LABELS[luck.element_roles.stem]}</span>} ·{" "}
          {elementLabel(luck.pillar.branch_element)}
          {ROLE_LABELS[luck.element_roles.branch] && <span className={`ml-1 text-xs ${GOLD_TEXT}`}>{ROLE_LABELS[luck.element_roles.branch]}</span>}
        </dd>
        <dd className={IVORY_TEXT}>
          <span className={`mr-2 text-xs ${MUTED_TEXT}`}>내 사주와</span>
          {luck.interactions.length
            ? luck.interactions
                .map((item) => `${item.name}(${positionList(item.positions.filter((key) => key !== "annual_luck"))})`)
                .join(", ")
            : "특별히 부딪치거나 합을 이루는 글자 없음"}
        </dd>
      </dl>
      <p className={`mt-4 text-[11px] ${MUTED_TEXT}`}>
        {formatKoreanDate(annual.starts_at)} 입춘부터 {formatKoreanDate(annual.ends_at)} 입춘 전까지 · 간지·관계는 실제 계산값
      </p>
    </SajuFrame>
  );
}

function ReadingRow({ icon, label, items }: { icon: ReactNode; label: string; items: string[] }) {
  return (
    <div>
      <span className={`${SERIF} inline-flex items-center gap-1.5 rounded-full border border-[#b8923e]/50 bg-[#efdcb4] px-3 py-1 text-sm font-semibold text-[#5b3f2a]`}>
        {icon}
        {label}
      </span>
      <ul className="mt-2 grid gap-1.5">
        {items.map((item) => (
          <li key={item} className="flex gap-2 text-sm leading-6 break-keep text-[#3b2c5a]">
            <span aria-hidden="true" className="text-[#b8923e]">
              ·
            </span>
            {item}
          </li>
        ))}
      </ul>
    </div>
  );
}
