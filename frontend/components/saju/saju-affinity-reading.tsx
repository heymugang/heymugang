import { HeartHandshake } from "lucide-react";
import type { SajuReading, SajuReadingTone } from "@/lib/saju-chart-types";
import { elementLabel } from "@/lib/saju-labels";
import { SERIF, elementStyle } from "@/lib/saju-theme";
import { FramedSection } from "./saju-ornaments";

const TONE_LABEL: Record<SajuReadingTone, string> = { positive: "힘이 되는 인연", neutral: "무난한 인연", caution: "거리 조절이 필요한 인연" };

/** 오행 궁합: 상대 일간의 오행별 기초 성향(두 사람의 사주 전체를 본 궁합은 아닙니다). */
export function SajuAffinityReading({ reading }: { reading: SajuReading }) {
  return (
    <FramedSection
      id="saju-affinity-title"
      icon={<HeartHandshake className="size-7" strokeWidth={1.4} />}
      title="오행 궁합"
      description="상대의 일간이 어떤 오행인지에 따라 나와 어울리는 기초 성향이에요. 실제 궁합은 두 사람의 사주 전체를 함께 봐야 해요."
    >
      <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {reading.affinities.map((item) => {
          const style = elementStyle(item.element);
          return (
            <li key={item.element} className={`rounded-[6px] border bg-[#15102a]/60 p-4 ${style.border}`}>
              <p className={`${SERIF} text-base font-semibold ${style.text}`}>{elementLabel(item.element)} 일간</p>
              <p className={`mt-1 text-[11px] ${item.tone === "positive" ? "text-[#e3c272]" : item.tone === "caution" ? "text-[#f0958a]" : "text-[#a99cc9]"}`}>
                {TONE_LABEL[item.tone]}
              </p>
              <p className="mt-2 text-sm leading-6 break-keep text-[#f7efdc]/85">{item.text}</p>
            </li>
          );
        })}
      </ul>
    </FramedSection>
  );
}
