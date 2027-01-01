import type { ReactNode } from "react";
import { GOLD_TEXT, IVORY_TEXT, MUTED_TEXT, PANEL, SERIF } from "@/lib/saju-theme";

/** 액자 모서리: 안쪽으로 꺾인 금빛 전통 문양 */
export function CornerOrnaments({ className = "text-[#d9b45a]" }: { className?: string }) {
  const corner = (position: string, rotate: string) => (
    <svg
      aria-hidden="true"
      viewBox="0 0 28 28"
      className={`pointer-events-none absolute size-6 sm:size-7 ${position} ${rotate} ${className}`}
      fill="none"
      stroke="currentColor"
    >
      <path d="M1 12V1h11" strokeWidth="1.6" />
      <path d="M5 16V5h11" strokeWidth="0.9" opacity="0.7" />
      <path d="M1 12h4M12 1v4" strokeWidth="0.9" />
      <rect x="8" y="8" width="3" height="3" transform="rotate(45 9.5 9.5)" fill="currentColor" stroke="none" />
    </svg>
  );
  return (
    <>
      {corner("-top-px -left-px", "")}
      {corner("-top-px -right-px", "rotate-90")}
      {corner("-right-px -bottom-px", "rotate-180")}
      {corner("-bottom-px -left-px", "-rotate-90")}
    </>
  );
}

/** 금테 이중 액자(레퍼런스의 금빛 테두리 카드). 안쪽 바탕은 tone 으로 고릅니다. */
export function SajuFrame({
  children,
  className = "",
  tone = "night",
  as: Tag = "div",
  labelledBy,
}: {
  children: ReactNode;
  className?: string;
  tone?: "night" | "ivory";
  as?: "div" | "section" | "article" | "li";
  labelledBy?: string;
}) {
  const surface =
    tone === "ivory"
      ? "bg-linear-to-b from-[#fbf5e8] to-[#efe2c6] text-[#2a1f3d] shadow-[0_24px_60px_-30px_rgba(0,0,0,0.9)]"
      : `${PANEL} shadow-[0_18px_40px_-24px_rgba(0,0,0,0.85)]`;
  return (
    <Tag aria-labelledby={labelledBy} className={`relative rounded-[6px] border border-[#d9b45a]/60 ${surface} ${className}`}>
      <span aria-hidden="true" className="pointer-events-none absolute inset-[5px] rounded-[3px] border border-[#d9b45a]/25" />
      <CornerOrnaments className={tone === "ivory" ? "text-[#b8923e]" : "text-[#d9b45a]"} />
      {children}
    </Tag>
  );
}

/** 레퍼런스 배치: 왼쪽에 아이콘·제목·설명, 금빛 세로선, 오른쪽에 내용 */
export function FramedSection({
  id,
  icon,
  title,
  description,
  aside,
  children,
}: {
  id: string;
  icon: ReactNode;
  title: string;
  description: ReactNode;
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <SajuFrame as="section" labelledBy={id} className="px-5 py-6 sm:px-8 sm:py-8">
      <div className="relative grid gap-6 lg:grid-cols-[15rem_1px_1fr] lg:gap-8">
        <div>
          <div className="flex items-center gap-3">
            <span aria-hidden="true" className="text-[#e3c272]">
              {icon}
            </span>
            <h2 id={id} className={`${SERIF} text-xl font-semibold sm:text-2xl ${IVORY_TEXT}`}>
              {title}
            </h2>
          </div>
          <div className={`mt-3 text-sm leading-relaxed break-keep ${MUTED_TEXT}`}>{description}</div>
          {aside && <div className="mt-5">{aside}</div>}
        </div>
        <span aria-hidden="true" className="hidden bg-linear-to-b from-transparent via-[#d9b45a]/50 to-transparent lg:block" />
        <div className="min-w-0">{children}</div>
      </div>
    </SajuFrame>
  );
}

/** 가운데 구름 문양이 있는 금빛 구분선 */
export function CloudDivider({ className = "" }: { className?: string }) {
  return (
    <div aria-hidden="true" className={`flex items-center gap-3 text-[#d9b45a]/70 ${className}`}>
      <span className="h-px flex-1 bg-linear-to-r from-transparent to-[#d9b45a]/60" />
      <CloudMark className="h-3.5 w-11" />
      <span className="h-px flex-1 bg-linear-to-l from-transparent to-[#d9b45a]/60" />
    </div>
  );
}

/** 구름 문양(제목 옆 장식) */
export function CloudMark({ className = "h-3 w-9" }: { className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 48 16" className={className} fill="none" stroke="currentColor" strokeWidth="1.3">
      <path d="M4 12c0-3 3-5 6-3 1-4 7-4 8 0 2-2 6-1 6 3" />
      <path d="M24 12c0-3 3-5 6-3 1-4 7-4 8 0 2-2 6-1 6 3" />
      <path d="M2 14h44" strokeWidth="0.8" />
    </svg>
  );
}

/** 섹션 제목(액자 밖 영역용): 작은 한자 + 제목 + 설명 */
export function SectionHeading({
  id,
  hanja,
  title,
  description,
  action,
}: {
  id?: string;
  hanja: string;
  title: string;
  description?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <p className={`${SERIF} text-xs tracking-[0.35em] ${GOLD_TEXT}`}>{hanja}</p>
        <h2 id={id} className={`${SERIF} mt-1 text-xl font-semibold sm:text-2xl ${IVORY_TEXT}`}>
          {title}
        </h2>
        {description && <p className={`mt-1.5 text-sm break-keep ${MUTED_TEXT}`}>{description}</p>}
      </div>
      {action}
    </div>
  );
}
