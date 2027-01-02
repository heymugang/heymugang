"use client";

import { useState, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import type { SajuChartResponse, SajuPillarDetail, SajuPillarKey, SajuUsefulGodMethod } from "@/lib/saju-chart-types";
import {
  AGREEMENT_LABELS,
  DIRECTION_LABELS,
  LUCKY_BASIS_LABELS,
  PARTNER_FIT_LABELS,
  PILLAR_LABELS,
  RELATION_LABELS,
  ROLE_LABELS,
  SINSAL_BASIS_LABELS,
  TEN_GOD_GROUP_LABELS,
  USEFUL_GOD_STATUS_LABELS,
  elementLabel,
  elementList,
  formatKoreanDate,
  positionList,
  rationaleLabel,
} from "@/lib/saju-labels";
import { GOLD_TEXT, IVORY_TEXT, LAVENDER_TEXT, MUTED_TEXT, SERIF } from "@/lib/saju-theme";
import { PillarHanja } from "./saju-hanja";
import { SajuFrame } from "./saju-ornaments";

const ORDER: SajuPillarKey[] = ["hour", "day", "month", "year"];
const cell = "border-t border-[#c9b6ef]/10 px-2 py-2 text-center align-top";
const headCell = `px-2 py-2 text-center text-xs font-medium ${MUTED_TEXT}`;

/** 전문 명리 데이터(계산값 그대로). 기본은 접혀 있습니다. */
export function SajuExpertDetails({ chart }: { chart: SajuChartResponse }) {
  return (
    <SajuFrame as="section" labelledBy="saju-expert-title">
      <details className="group relative">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-4 rounded-2xl px-5 py-5 outline-none focus-visible:ring-2 focus-visible:ring-[#e3c272]/60 sm:px-7 [&::-webkit-details-marker]:hidden">
          <span>
            <span className={`${SERIF} block text-xs tracking-[0.35em] ${GOLD_TEXT}`}>命理 詳細</span>
            <span id="saju-expert-title" className={`${SERIF} mt-1 block text-xl font-semibold sm:text-2xl ${IVORY_TEXT}`}>
              명리 데이터 상세보기
            </span>
            <span className={`mt-1 block text-sm ${MUTED_TEXT}`}>지장간·십성·십이운성, 용신, 합충, 신살, 대운·월운 전체 계산값</span>
          </span>
          <ChevronDown className="size-5 shrink-0 text-[#e3c272] transition-transform group-open:rotate-180" aria-hidden="true" />
        </summary>
        <div className="grid gap-6 px-5 pb-7 sm:px-7">
          <Block title="원국 상세 (지장간·십성·십이운성)">
            <NatalTable chart={chart} />
          </Block>
          <div className="grid gap-6 lg:grid-cols-2">
            <Block title="용신·희신 (억부와 조후를 따로 판단)">
              <UsefulGodDetail chart={chart} />
            </Block>
            <Block title="신강·신약 근거">
              <StrengthDetail chart={chart} />
            </Block>
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Block title="합·충·형·파·해">
              {chart.interactions.length ? (
                <ul className="grid gap-1.5 text-sm">
                  {chart.interactions.map((item) => (
                    <li key={`${item.name}-${item.positions.join()}`} className={IVORY_TEXT}>
                      {item.name}
                      <span className={`ml-2 text-xs ${MUTED_TEXT}`}>
                        {positionList(item.positions)}
                        {item.result_element && ` · ${elementLabel(item.result_element)}`}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <Empty>원국 안에서 찾은 관계가 없어요.</Empty>
              )}
            </Block>
            <Block title="신살·귀인">
              {chart.nobles.length + chart.sinsal.length ? (
                <ul className="grid gap-1.5 text-sm">
                  {[...chart.nobles, ...chart.sinsal].map((item) => (
                    <li key={`${item.code}-${item.basis}`} className={IVORY_TEXT}>
                      <span className={item.kind === "noble" ? GOLD_TEXT : ""}>{item.name}</span>
                      <span className={`ml-2 text-xs ${MUTED_TEXT}`}>
                        {positionList(item.positions)} · {SINSAL_BASIS_LABELS[item.basis] ?? item.basis}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <Empty>원국에서 찾은 신살·귀인이 없어요.</Empty>
              )}
              <p className={`mt-3 text-xs ${MUTED_TEXT}`}>신살은 참고 지표이며 길흉을 단정하지 않아요.</p>
            </Block>
          </div>
          <Block title="대운 전체">
            <MajorLuckTable chart={chart} />
          </Block>
          <Block title="월운 (절기 기준 12개월)">
            <MonthlyLuck chart={chart} />
          </Block>
          <div className="grid gap-6 lg:grid-cols-2">
            <Block title="오행별 상생·상극 (궁합 기초)">
              <AffinityTable chart={chart} />
            </Block>
            <Block title="계산 정보">
              <CalculationInfo chart={chart} />
            </Block>
          </div>
        </div>
      </details>
    </SajuFrame>
  );
}

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="min-w-0 rounded-[6px] border border-[#d9b45a]/20 bg-[#15102a]/60 p-4 sm:p-5">
      <h3 className={`${SERIF} mb-3 text-base font-semibold ${GOLD_TEXT}`}>{title}</h3>
      {children}
    </div>
  );
}

function Empty({ children }: { children: ReactNode }) {
  return <p className={`text-sm ${MUTED_TEXT}`}>{children}</p>;
}

function NatalTable({ chart }: { chart: SajuChartResponse }) {
  const byKey = new Map(chart.pillars.map((detail) => [detail.key, detail]));
  const rows: { label: string; render: (detail: SajuPillarDetail) => ReactNode }[] = [
    { label: "천간 십성", render: (d) => d.stem_ten_god?.name ?? "일간" },
    { label: "간지", render: (d) => <PillarHanja pillar={d.pillar} size="sm" /> },
    { label: "지지 십성", render: (d) => d.branch_ten_god.name },
    {
      label: "지장간",
      render: (d) => (
        <span className="grid gap-0.5">
          {d.hidden_stems.map((hidden) => (
            <span key={hidden.stem}>
              {hidden.stem} <span className={MUTED_TEXT}>{hidden.ten_god.name}</span>
            </span>
          ))}
        </span>
      ),
    },
    { label: "십이운성", render: (d) => d.twelve_stage },
    { label: "자좌(좌법)", render: (d) => d.self_twelve_stage },
  ];
  return (
    <div className="overflow-x-auto">
      <table className={`w-full min-w-[28rem] text-sm ${IVORY_TEXT}`}>
        <thead>
          <tr>
            <th className={headCell} scope="col">
              <span className="sr-only">항목</span>
            </th>
            {ORDER.map((key) => (
              <th key={key} className={headCell} scope="col">
                {PILLAR_LABELS[key]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label}>
              <th scope="row" className={`${cell} text-left text-xs font-medium whitespace-nowrap ${MUTED_TEXT}`}>
                {row.label}
              </th>
              {ORDER.map((key) => {
                const detail = byKey.get(key);
                return (
                  <td key={key} className={cell}>
                    {detail ? row.render(detail) : <span className={MUTED_TEXT}>미상</span>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MethodRow({ title, method }: { title: string; method: SajuUsefulGodMethod }) {
  return (
    <div className="rounded-lg bg-[#1f1838]/80 p-3">
      <p className={`text-sm font-semibold ${IVORY_TEXT}`}>
        {title} <span className={`ml-1 text-xs font-normal ${LAVENDER_TEXT}`}>{USEFUL_GOD_STATUS_LABELS[method.status] ?? method.status}</span>
      </p>
      {method.primary_element ? (
        <p className={`mt-1 text-sm ${IVORY_TEXT}`}>
          용신 {elementLabel(method.primary_element)} · 희신 {elementLabel(method.favorable_element)} · 기신{" "}
          {elementLabel(method.unfavorable_element)}
          {method.alternatives.length > 0 && (
            <span className={`ml-1 text-xs ${MUTED_TEXT}`}>(대안 {method.alternatives.map((g) => TEN_GOD_GROUP_LABELS[g] ?? elementLabel(g)).join(", ")})</span>
          )}
        </p>
      ) : (
        <p className={`mt-1 text-sm ${MUTED_TEXT}`}>
          {method.status === "undetermined" ? "기준상 판단하지 않았어요(임의로 정하지 않음)." : "계절상 보완할 오행이 없어요."}
        </p>
      )}
      <p className={`mt-1 text-xs ${MUTED_TEXT}`}>근거: {method.rationale_codes.map(rationaleLabel).join(" · ")}</p>
    </div>
  );
}

function UsefulGodDetail({ chart }: { chart: SajuChartResponse }) {
  const useful = chart.useful_god;
  return (
    <div className="grid gap-2">
      <MethodRow title="억부" method={useful.eokbu} />
      <MethodRow title="조후" method={useful.johu} />
      <p className={`text-xs ${MUTED_TEXT}`}>
        {AGREEMENT_LABELS[useful.agreement] ?? useful.agreement} · 행운 정보 기준: {LUCKY_BASIS_LABELS[useful.lucky_basis] ?? useful.lucky_basis} (도움{" "}
        {elementList(useful.lucky_elements)}, 주의 {elementList(useful.caution_elements)})
      </p>
    </div>
  );
}

function StrengthDetail({ chart }: { chart: SajuChartResponse }) {
  const strength = chart.strength;
  const total = Object.values(strength.group_weights).reduce((sum, value) => sum + value, 0);
  return (
    <div className="grid gap-3">
      <ul className="grid gap-1.5 text-sm">
        {Object.entries(TEN_GOD_GROUP_LABELS).map(([group, label]) => (
          <li key={group} className="grid grid-cols-[3rem_1fr_3.5rem] items-center gap-2">
            <span className={IVORY_TEXT}>{label}</span>
            <span className="h-1.5 overflow-hidden rounded-full bg-[#c9b6ef]/10">
              <span
                className={`block h-full rounded-full ${group === "peer" || group === "resource" ? "bg-[#e3c272]" : "bg-[#c9b6ef]/60"}`}
                style={{ width: total ? `${((strength.group_weights[group] ?? 0) / total) * 100}%` : "0%" }}
              />
            </span>
            <span className={`text-right text-xs tabular-nums ${MUTED_TEXT}`}>{(strength.group_weights[group] ?? 0).toFixed(2)}</span>
          </li>
        ))}
      </ul>
      <p className={`text-xs ${MUTED_TEXT}`}>
        일간을 뺀 가중치 합 {total.toFixed(1)} 중 비겁·인성(금색) 비율 {strength.score.toFixed(1)}점
        {!strength.hour_known && " · 시주 없이 계산"}
      </p>
    </div>
  );
}

function MajorLuckTable({ chart }: { chart: SajuChartResponse }) {
  const major = chart.major_luck;
  return (
    <>
      <p className={`mb-3 text-xs ${MUTED_TEXT}`}>
        {DIRECTION_LABELS[major.direction] ?? major.direction} · 절기까지 {major.days_to_jeol.toFixed(2)}일 ÷ 3 = {major.start_age_precise.toFixed(2)}년 →
        대운수 {major.start_age} ({major.start_date}부터)
        {major.start_age_approximate && " · 태어난 시간을 몰라 정오 기준 근삿값(약 ±2개월)"}
      </p>
      <div className="overflow-x-auto">
        <table className={`w-full min-w-[36rem] text-sm ${IVORY_TEXT}`}>
          <thead>
            <tr>
              {["나이(만)", "기간", "간지", "십성", "십이운성", "오행 역할"].map((label) => (
                <th key={label} className={headCell} scope="col">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {major.cycles.map((cycle) => (
              <tr key={cycle.order} className={cycle.order === chart.current_major_luck_order ? "bg-[#e3c272]/[0.07]" : ""}>
                <td className={cell}>
                  {cycle.start_age}~{cycle.end_age}
                  {cycle.order === chart.current_major_luck_order && <span className={`ml-1 text-xs ${GOLD_TEXT}`}>지금</span>}
                </td>
                <td className={`${cell} text-xs ${MUTED_TEXT}`}>
                  {cycle.start_date} ~ {cycle.end_date}
                </td>
                <td className={cell}>
                  <PillarHanja pillar={cycle.luck.pillar} size="sm" horizontal />
                </td>
                <td className={cell}>
                  {cycle.luck.stem_ten_god.name}·{cycle.luck.branch_ten_god.name}
                </td>
                <td className={cell}>{cycle.luck.twelve_stage}</td>
                <td className={`${cell} text-xs`}>
                  {[cycle.luck.element_roles.stem, cycle.luck.element_roles.branch].map((role) => ROLE_LABELS[role] || "-").join(" · ")}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function MonthlyLuck({ chart }: { chart: SajuChartResponse }) {
  const [selectedYear, setSelectedYear] = useState<number | null>(null);
  const group = chart.monthly_luck.find((item) => item.saju_year === selectedYear) ?? chart.monthly_luck[0];
  if (!group) return <Empty>월운 데이터가 없어요.</Empty>;
  return (
    <>
      <div className="mb-3 flex gap-2" role="group" aria-label="월운 연도 선택">
        {chart.monthly_luck.map((item) => (
          <button
            key={item.saju_year}
            type="button"
            aria-pressed={item.saju_year === group.saju_year}
            onClick={() => setSelectedYear(item.saju_year)}
            className={`rounded-full border px-3 py-1 text-xs outline-none focus-visible:ring-2 focus-visible:ring-[#e3c272]/60 ${
              item.saju_year === group.saju_year ? "border-[#e3c272]/70 bg-[#e3c272]/10 text-[#e3c272]" : "border-[#c9b6ef]/25 text-[#c9b6ef]"
            }`}
          >
            {item.saju_year}년
          </button>
        ))}
      </div>
      <ul className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-6">
        {group.months.map((month) => (
          <li key={month.order} className="rounded-lg bg-[#1f1838]/80 p-3 text-center">
            <p className={`text-xs ${MUTED_TEXT}`}>
              {month.jeol_name} · {formatKoreanDate(month.starts_at)}
            </p>
            <p className="mt-1.5">
              <PillarHanja pillar={month.luck.pillar} size="sm" horizontal />
            </p>
            <p className={`mt-1 text-xs ${LAVENDER_TEXT}`}>
              {month.luck.stem_ten_god.name}·{month.luck.branch_ten_god.name}
            </p>
          </li>
        ))}
      </ul>
    </>
  );
}

function AffinityTable({ chart }: { chart: SajuChartResponse }) {
  return (
    <div className="overflow-x-auto">
      <table className={`w-full min-w-[22rem] text-sm ${IVORY_TEXT}`}>
        <thead>
          <tr>
            {["오행", "나와의 관계", "십성", "역할", "상대 일간일 때"].map((label) => (
              <th key={label} className={headCell} scope="col">
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {chart.element_affinities.map((item) => (
            <tr key={item.element}>
              <td className={cell}>{elementLabel(item.element)}</td>
              <td className={cell}>{RELATION_LABELS[item.relation_to_day_master] ?? item.relation_to_day_master}</td>
              <td className={cell}>{TEN_GOD_GROUP_LABELS[item.ten_god_group] ?? item.ten_god_group}</td>
              <td className={cell}>{ROLE_LABELS[item.role] || "-"}</td>
              <td className={cell}>{PARTNER_FIT_LABELS[item.partner_fit] ?? item.partner_fit}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CalculationInfo({ chart }: { chart: SajuChartResponse }) {
  const rows = [
    { label: "계산 기준일", value: chart.reference_date },
    { label: "일주 기준 날짜", value: chart.pillar_day_date },
    { label: "자시 기준", value: chart.zi_hour_rule === "unified" ? "통자시(23시부터 다음 날)" : "야자시·조자시 구분" },
    { label: "시간 보정", value: "한국 표준시(서머타임 제외), 진태양시 보정 없음" },
    { label: "계산 버전", value: `만세력 ${chart.engine_version} · 분석 ${chart.analysis_version}` },
  ];
  return (
    <>
      <dl className="grid gap-1.5 text-sm">
        {rows.map((row) => (
          <div key={row.label} className="grid grid-cols-[6.5rem_1fr] gap-2">
            <dt className={`text-xs ${MUTED_TEXT}`}>{row.label}</dt>
            <dd className={IVORY_TEXT}>{row.value}</dd>
          </div>
        ))}
      </dl>
      <p className={`mt-3 text-xs break-keep ${MUTED_TEXT}`}>
        명리학은 유파마다 기준이 달라요. 지장간(월률분야), 십이운성(화토동법), 조후 규칙 등 헤이무강이 택한 기준은 문서로 정리해 두었고, 명리 전문가
        검토로 확정할 예정이에요.
      </p>
    </>
  );
}
