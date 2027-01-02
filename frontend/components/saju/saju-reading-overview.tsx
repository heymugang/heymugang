import { ScrollText } from "lucide-react";
import type { SajuReading } from "@/lib/saju-chart-types";
import { GOLD_TEXT, IVORY_TEXT, LAVENDER_TEXT, MUTED_TEXT, SERIF } from "@/lib/saju-theme";
import { FramedSection } from "./saju-ornaments";

/** 성격과 평생 운세: 백엔드 규칙 기반 풀이(reading.personality·lifetime)를 그대로 보여 줍니다. */
export function SajuReadingOverview({ reading }: { reading: SajuReading }) {
  const { personality, lifetime } = reading;
  return (
    <FramedSection
      id="saju-overview-title"
      icon={<ScrollText className="size-7" strokeWidth={1.4} />}
      title="성격과 평생 운세"
      description="일간·오행·십성·용신·대운을 함께 살펴 만수도령이 정리한 풀이예요."
    >
      <div className="grid gap-6 xl:grid-cols-2">
        <article>
          <p className={`${SERIF} text-xs tracking-[0.3em] ${GOLD_TEXT}`}>性格</p>
          <h3 className={`${SERIF} mt-1 text-lg font-semibold break-keep sm:text-xl ${IVORY_TEXT}`}>{personality.headline}</h3>
          <p className={`mt-3 text-sm leading-7 break-keep text-[#f7efdc]/90`}>{personality.summary}</p>
          <div className="mt-4 grid gap-3">
            <ReadingList title="빛나는 점" items={personality.strengths} tone="good" />
            <ReadingList title="살펴 두면 좋은 점" items={personality.cautions} tone="caution" />
          </div>
        </article>
        <article className="rounded-[6px] border border-[#d9b45a]/20 bg-[#15102a]/60 p-5">
          <p className={`${SERIF} text-xs tracking-[0.3em] ${GOLD_TEXT}`}>平生運</p>
          <p className={`${SERIF} mt-2 text-base leading-7 break-keep ${IVORY_TEXT}`}>{lifetime.summary}</p>
          <div className="mt-3 grid gap-2.5">
            {lifetime.paragraphs.map((paragraph) => (
              <p key={paragraph} className={`text-sm leading-7 break-keep ${LAVENDER_TEXT}`}>
                {paragraph}
              </p>
            ))}
          </div>
        </article>
      </div>
    </FramedSection>
  );
}

function ReadingList({ title, items, tone }: { title: string; items: string[]; tone: "good" | "caution" }) {
  return (
    <div className="rounded-[5px] border border-[#d9b45a]/20 bg-[#15102a]/50 p-4">
      <p className={`text-xs font-semibold ${tone === "good" ? GOLD_TEXT : LAVENDER_TEXT}`}>{title}</p>
      <ul className="mt-2 grid gap-1.5">
        {items.map((item) => (
          <li key={item} className={`flex gap-2 text-sm leading-6 break-keep ${IVORY_TEXT}`}>
            <span aria-hidden="true" className={tone === "good" ? GOLD_TEXT : MUTED_TEXT}>
              {tone === "good" ? "✦" : "·"}
            </span>
            {item}
          </li>
        ))}
      </ul>
    </div>
  );
}
