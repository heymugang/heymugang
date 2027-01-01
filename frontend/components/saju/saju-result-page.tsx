"use client";

import Image from "next/image";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import type { SajuChartResponse } from "@/lib/saju-chart-types";
import { GOLD_TEXT, IVORY_TEXT, LAVENDER_TEXT, MUTED_TEXT, SAJU_BACKGROUND, SERIF } from "@/lib/saju-theme";
import { useSajuChartStore } from "@/store/saju-chart-store";
import { MansuExpression } from "./mansu-expression";
import { SajuAffinityReading } from "./saju-affinity-reading";
import { SajuElementPanel } from "./saju-element-panel";
import { SajuExpertDetails } from "./saju-expert-details";
import { SajuFieldCards } from "./saju-field-cards";
import { SajuFootnote, SajuLetter, SajuLuckyCard } from "./saju-letter";
import { SajuLifeTimeline } from "./saju-life-timeline";
import { SajuMonthlyReading } from "./saju-monthly-reading";
import { CloudMark, SajuFrame } from "./saju-ornaments";
import { SajuPillarBoard } from "./saju-pillar-board";
import { SajuReadingOverview } from "./saju-reading-overview";
import { Mountains, Pavilion, PlumBranch } from "./saju-scenery";
import { SajuYearCards } from "./saju-year-cards";

const backLinkClass =
  "inline-flex items-center gap-2 rounded-full border border-[#d9b45a]/50 bg-[#d9b45a]/10 px-4 py-2 text-sm text-[#e3c272] outline-none transition-colors hover:bg-[#d9b45a]/20 focus-visible:ring-2 focus-visible:ring-[#e3c272]/60";

export function SajuResultPage() {
  const chart = useSajuChartStore((state) => state.chart);
  const name = useSajuChartStore((state) => state.name);
  return (
    <main className={`flex-1 ${SAJU_BACKGROUND}`}>
      {chart ? (
        <>
          <ResultHero chart={chart} name={name} />
          <div className="mx-auto grid w-full max-w-[75rem] gap-8 px-4 pb-14 sm:gap-10 sm:px-6 lg:px-8">
            <SajuPillarBoard chart={chart} />
            <SajuElementPanel chart={chart} />
            <SajuReadingOverview reading={chart.reading} />
            <SajuLifeTimeline chart={chart} />
            <SajuYearCards chart={chart} />
            <SajuMonthlyReading chart={chart} />
            <SajuFieldCards reading={chart.reading} />
            <SajuAffinityReading reading={chart.reading} />
            <SajuLuckyCard chart={chart} />
            <SajuExpertDetails chart={chart} />
            <SajuLetter name={name} letter={chart.reading.letter} />
            <SajuFootnote chart={chart} />
            <div className="flex justify-center">
              <Link href="/saju" className={backLinkClass}>
                <ArrowLeft className="size-4" aria-hidden="true" />
                다른 사주 보기
              </Link>
            </div>
          </div>
        </>
      ) : (
        <div className="mx-auto w-full max-w-[75rem] px-4 py-12 sm:px-6">
          <EmptyResult />
        </div>
      )}
    </main>
  );
}

function ResultHero({ chart, name }: { chart: SajuChartResponse; name: string }) {
  const lunar = chart.lunar_date;
  const facts = [
    `양력 ${chart.solar_date}`,
    `음력 ${lunar.year}년 ${lunar.is_leap_month ? "윤" : ""}${lunar.month}월 ${lunar.day}일`,
    chart.birth_time ? `${chart.birth_time} 출생` : "태어난 시간 모름",
    chart.gender === "female" ? "여성" : "남성",
  ];
  const notices = [...chart.warnings, ...chart.notes];
  return (
    <header className="relative overflow-hidden">
      {/* 레퍼런스의 배경: 매화 가지, 먼 산, 정자 */}
      <PlumBranch className="absolute -top-2 -left-6 w-56 opacity-80 sm:w-72" />
      <PlumBranch flip className="absolute right-0 bottom-24 hidden w-56 opacity-70 lg:block" />
      <Mountains className="absolute inset-x-0 bottom-0 h-40 w-full" />
      <Pavilion className="absolute bottom-16 left-[6%] hidden w-28 opacity-90 md:block" />

      <div className="relative mx-auto grid w-full max-w-[75rem] items-center gap-6 px-4 pt-10 pb-14 sm:px-6 md:grid-cols-[1fr_22rem] lg:grid-cols-[1fr_28rem] lg:px-8">
        <div className="md:pl-[8%]">
          <Link href="/saju" className={`${backLinkClass} mb-6`}>
            <ArrowLeft className="size-4" aria-hidden="true" />
            입력 화면으로
          </Link>
          <h1 className={`${SERIF} text-4xl leading-tight font-bold break-keep drop-shadow-[0_2px_12px_rgba(0,0,0,0.6)] sm:text-6xl ${IVORY_TEXT}`}>
            {name ? `${name}님의` : "그대의"}
            <br />
            사주풀이
            <CloudMark className="ml-3 inline-block h-5 w-14 align-middle text-[#e3c272]" />
          </h1>
          <p className={`mt-4 flex items-center gap-3 text-base sm:text-lg ${LAVENDER_TEXT}`}>
            <span aria-hidden="true" className="h-5 w-0.5 bg-[#e3c272]" />
            타고난 기운과 인생의 흐름
          </p>
          <ul className="mt-5 flex flex-wrap gap-2">
            {facts.map((fact) => (
              <li key={fact} className="rounded-full border border-[#d9b45a]/35 bg-[#15102a]/70 px-3 py-1 text-sm text-[#f7efdc]">
                {fact}
              </li>
            ))}
          </ul>
          {chart.pillar_day_date !== chart.solar_date && (
            <p className={`mt-3 text-sm ${MUTED_TEXT}`}>자시(23시 이후) 출생이라 일주는 {chart.pillar_day_date} 날짜로 계산했어요.</p>
          )}
          {notices.length > 0 && (
            <ul className="mt-4 grid max-w-xl gap-1.5 rounded-[6px] border border-[#d9b45a]/30 bg-[#15102a]/75 px-4 py-3 text-sm">
              {notices.map((notice) => (
                <li
                  key={`${notice.code}-${notice.message}`}
                  className={`flex gap-2 break-keep ${notice.code.includes("unknown") ? GOLD_TEXT : LAVENDER_TEXT}`}
                >
                  <span aria-hidden="true">·</span>
                  {notice.message}
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="relative mx-auto w-72 sm:w-80 md:w-full">
          <span
            aria-hidden="true"
            className="absolute inset-[10%] rounded-full bg-[radial-gradient(closest-side,rgba(227,194,114,0.32),rgba(201,182,239,0.16)_60%,transparent)] blur-2xl"
          />
          <Image
            src="/images/mansu-doryeong.webp"
            alt="갓을 쓰고 보라색 한복을 입은 하얀 강아지 만수도령이 책상에 사주책을 펼쳐 놓은 모습"
            width={1312}
            height={1199}
            priority
            sizes="(min-width: 1024px) 448px, (min-width: 768px) 352px, 320px"
            className="relative h-auto w-full drop-shadow-[0_16px_30px_rgba(0,0,0,0.6)]"
          />
        </div>
      </div>
    </header>
  );
}

function EmptyResult() {
  return (
    <SajuFrame className="mx-auto flex max-w-xl flex-col items-center px-6 py-10 text-center">
      <MansuExpression mood="surprised" className="relative w-52" />
      <h1 className={`${SERIF} relative mt-4 text-2xl font-semibold ${IVORY_TEXT}`}>볼 수 있는 사주가 없어요</h1>
      <p className={`relative mt-2 text-sm break-keep ${MUTED_TEXT}`}>
        입력한 정보는 저장하지 않아서, 새로고침하거나 주소로 바로 들어오면 결과가 사라져요. 다시 입력해 주시개!
      </p>
      <Link href="/saju" className={`${backLinkClass} relative mt-6`}>
        <ArrowLeft className="size-4" aria-hidden="true" />
        사주 입력하러 가기
      </Link>
    </SajuFrame>
  );
}
