import type { SajuPillar } from "@/lib/saju-chart-types";
import { elementLabel } from "@/lib/saju-labels";
import { SERIF, elementStyle } from "@/lib/saju-theme";

const SIZE = {
  sm: "text-xl",
  md: "text-3xl",
  lg: "text-5xl sm:text-6xl",
};

/** 간지 두 글자를 오행 색으로 크게 표시합니다(천간 위, 지지 아래). */
export function PillarHanja({ pillar, size = "md", horizontal = false }: { pillar: SajuPillar; size?: keyof typeof SIZE; horizontal?: boolean }) {
  const stem = elementStyle(pillar.stem_element);
  const branch = elementStyle(pillar.branch_element);
  return (
    <span
      className={`${SERIF} inline-flex font-bold leading-none ${SIZE[size]} ${horizontal ? "flex-row gap-0.5" : "flex-col gap-1.5"}`}
      aria-label={`${pillar.name}(${pillar.stem_hanja}${pillar.branch_hanja}), 천간 ${elementLabel(pillar.stem_element)}, 지지 ${elementLabel(pillar.branch_element)}`}
    >
      <span aria-hidden="true" className={stem.text}>
        {pillar.stem_hanja}
      </span>
      <span aria-hidden="true" className={branch.text}>
        {pillar.branch_hanja}
      </span>
    </span>
  );
}
