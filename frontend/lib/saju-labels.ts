// 사주 API 코드 값 → 화면 표시 문구(표시용 포맷팅만, 계산·판단은 백엔드가 합니다).

export const ELEMENT_LABELS: Record<string, string> = {
  wood: "목(木)",
  fire: "화(火)",
  earth: "토(土)",
  metal: "금(金)",
  water: "수(水)",
};

export const ELEMENT_ORDER = ["wood", "fire", "earth", "metal", "water"];

// 오행 막대 색: 목 초록, 화 빨강, 토 황토, 금 회백, 수 남색(전통 오행 색)
export const ELEMENT_BAR_CLASS: Record<string, string> = {
  wood: "bg-emerald-500",
  fire: "bg-rose-500",
  earth: "bg-amber-500",
  metal: "bg-slate-400",
  water: "bg-indigo-600",
};

export const PILLAR_LABELS: Record<string, string> = { year: "연주", month: "월주", day: "일주", hour: "시주" };

export const YIN_YANG_LABELS: Record<string, string> = { yang: "양", yin: "음" };

export const STRENGTH_LABELS: Record<string, string> = {
  very_strong: "매우 신강",
  strong: "신강",
  balanced: "중화",
  weak: "신약",
  very_weak: "매우 신약",
};

export const TEN_GOD_GROUP_LABELS: Record<string, string> = {
  peer: "비겁",
  output: "식상",
  wealth: "재성",
  officer: "관성",
  resource: "인성",
};

export const USEFUL_GOD_STATUS_LABELS: Record<string, string> = {
  determined: "판단",
  undetermined: "판단 보류",
  required: "보완 필요",
  satisfied: "충분",
  not_required: "해당 없음",
};

export const LUCKY_BASIS_LABELS: Record<string, string> = {
  eokbu: "억부 기준",
  johu: "조후 기준",
  balance_supplement: "가장 약한 오행 보충 기준",
};

export const AGREEMENT_LABELS: Record<string, string> = {
  agree: "억부·조후 결과가 같아요",
  differ: "억부·조후 결과가 달라요",
  not_comparable: "억부·조후를 비교할 수 없어요",
};

export const DIRECTION_LABELS: Record<string, string> = { forward: "순행", backward: "역행" };

export const ROLE_LABELS: Record<string, string> = {
  useful: "용신",
  favorable: "희신",
  unfavorable: "기신",
  neutral: "",
};

export const TIMELINE_LABELS: Record<string, string> = {
  past: "지난 시기",
  current: "지금",
  future: "앞으로",
  unknown: "",
};

export const TONE_CLASS: Record<string, string> = {
  positive: "border-emerald-300/70 bg-emerald-50 text-emerald-800 dark:border-emerald-300/30 dark:bg-emerald-300/10 dark:text-emerald-200",
  neutral: "border-violet-300/70 bg-violet-50 text-[#4b3a6b] dark:border-violet-300/30 dark:bg-violet-300/10 dark:text-[#e9dcff]",
  caution: "border-amber-300/80 bg-amber-50 text-amber-800 dark:border-amber-300/30 dark:bg-amber-300/10 dark:text-amber-200",
};

export function elementLabel(code: string | null | undefined): string {
  return code ? (ELEMENT_LABELS[code] ?? code) : "-";
}

export function elementList(codes: string[]): string {
  return codes.length ? codes.map(elementLabel).join(", ") : "없음";
}

export function positionList(positions: string[]): string {
  return positions.map((key) => PILLAR_LABELS[key] ?? key).join("·");
}

/** UTC ISO 시각을 한국 날짜(YYYY. M. D.)로 표시합니다. */
export function formatKoreanDate(iso: string): string {
  return new Intl.DateTimeFormat("ko-KR", { timeZone: "Asia/Seoul", year: "numeric", month: "numeric", day: "numeric" }).format(
    new Date(iso),
  );
}

export const ELEMENT_HANJA: Record<string, string> = { wood: "木", fire: "火", earth: "土", metal: "金", water: "水" };
export const ELEMENT_NAMES: Record<string, string> = { wood: "목", fire: "화", earth: "토", metal: "금", water: "수" };

export const SINSAL_BASIS_LABELS: Record<string, string> = {
  day_stem: "일간 기준",
  month_branch: "월지 기준",
  year_branch: "연지 기준",
  day_branch: "일지 기준",
  day_pillar: "일주 기준",
  pillar: "기둥 기준",
};

export const RELATION_LABELS: Record<string, string> = {
  same: "같은 오행",
  generates: "내가 생함",
  generated_by: "나를 생함",
  controls: "내가 극함",
  controlled_by: "나를 극함",
};

export const PARTNER_FIT_LABELS: Record<string, string> = { positive: "도움", neutral: "보통", caution: "주의" };

export const RATIONALE_LABELS: Record<string, string> = {
  balanced_strength: "신강약이 중화 구간",
  strong_peer_heavy: "신강, 비겁이 인성보다 많음",
  strong_resource_heavy: "신강, 인성이 비겁보다 많음",
  weak_officer_heavy: "신약, 관성이 가장 무거움",
  weak_output_heavy: "신약, 식상이 가장 무거움",
  weak_wealth_heavy: "신약, 재성이 가장 무거움",
  season_winter: "겨울(해·자·축월) 출생",
  season_summer: "여름(사·오·미월) 출생",
  season_mild: "봄·가을 출생(조후 보완 불필요)",
};

export function rationaleLabel(code: string): string {
  if (code.startsWith("level_")) return `신강약 ${STRENGTH_LABELS[code.slice(6)] ?? code.slice(6)}`;
  if (code.startsWith("needed_percent_")) return `필요 오행 가중 비율 ${code.slice(15)}%`;
  return RATIONALE_LABELS[code] ?? code;
}
