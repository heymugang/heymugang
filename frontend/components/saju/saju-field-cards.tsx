import { BookOpen, Briefcase, Coins, Compass, Flower2, Heart, Store, Users, type LucideIcon } from "lucide-react";
import type { SajuFieldCode, SajuReading } from "@/lib/saju-chart-types";
import { IVORY_TEXT, MUTED_TEXT, SERIF } from "@/lib/saju-theme";
import { SajuFrame, SectionHeading } from "./saju-ornaments";

// 분야별 운세: 타고난 성향(원국)과 올해 흐름(세운)을 규칙 기반 풀이로 보여 줍니다. 건강운은 생활 습관 참고만 합니다.
type Field = { code: SajuFieldCode; title: string; icon: LucideIcon };

const FIELDS: Field[] = [
  { code: "love", title: "연애·결혼운", icon: Heart },
  { code: "wealth", title: "재물운", icon: Coins },
  { code: "career", title: "직장운", icon: Briefcase },
  { code: "business", title: "사업운", icon: Store },
  { code: "health", title: "건강운", icon: Flower2 },
  { code: "relationships", title: "인간관계운", icon: Users },
  { code: "study", title: "학업운", icon: BookOpen },
  { code: "travel", title: "이동운", icon: Compass },
];

export function SajuFieldCards({ reading }: { reading: SajuReading }) {
  const byCode = new Map(reading.fields.map((item) => [item.field, item]));
  return (
    <section aria-labelledby="saju-fields-title">
      <SectionHeading
        id="saju-fields-title"
        hanja="分野運"
        title="분야별 운세"
        description="위는 타고난 성향, 아래 금빛 글은 올해의 흐름이에요."
      />
      <ul className="grid gap-3 sm:grid-cols-2 sm:gap-4 lg:grid-cols-4">
        {FIELDS.map(({ code, title, icon: Icon }) => {
          const item = byCode.get(code);
          return (
            <SajuFrame key={code} as="li" className="flex flex-col px-4 pt-6 pb-5 sm:px-5">
              <div className="flex items-center gap-3">
                <Icon className="size-8 shrink-0 text-[#e3c272]" strokeWidth={1.2} aria-hidden="true" />
                <h3 className={`${SERIF} text-base font-semibold sm:text-lg ${IVORY_TEXT}`}>{title}</h3>
              </div>
              <p className={`mt-3 text-sm leading-6 break-keep ${MUTED_TEXT}`}>{item?.summary}</p>
              {item?.advice && (
                <p className="mt-3 border-t border-[#d9b45a]/20 pt-3 text-sm leading-6 break-keep text-[#f3dfa6]">{item.advice}</p>
              )}
            </SajuFrame>
          );
        })}
      </ul>
    </section>
  );
}
