// POST /saju/chart 요청·응답 타입: backend/persona/model/saju_chart_model.py 와 필드명이 같아야 합니다.
// 오행 코드는 wood·fire·earth·metal·water, 시각(starts_at 등)은 UTC ISO 문자열입니다.

export type SajuCalendarType = "solar" | "lunar";
export type SajuGender = "female" | "male";
export type SajuPillarKey = "year" | "month" | "day" | "hour";

export type SajuChartRequest = {
  calendar_type: SajuCalendarType;
  birth_year: number;
  birth_month: number;
  birth_day: number;
  /** "HH:MM". null 이면 출생 시간 미상(시주를 만들지 않습니다). */
  birth_time: string | null;
  is_leap_month: boolean;
  gender: SajuGender;
  zi_hour_rule?: "unified" | "split";
};

export type SajuPillar = {
  index: number;
  name: string;
  stem: string;
  branch: string;
  stem_hanja: string;
  branch_hanja: string;
  stem_element: string;
  branch_element: string;
  stem_yin_yang: string;
  branch_yin_yang: string;
};

export type SajuTenGod = {
  code: string;
  name: string;
  group: string;
};

export type SajuHiddenStem = {
  stem: string;
  element: string;
  weight: number;
  ten_god: SajuTenGod;
};

export type SajuPillarDetail = {
  key: SajuPillarKey;
  pillar: SajuPillar;
  stem_ten_god: SajuTenGod | null;
  branch_ten_god: SajuTenGod;
  hidden_stems: SajuHiddenStem[];
  twelve_stage: string;
  self_twelve_stage: string;
};

export type SajuDayMaster = {
  stem: string;
  stem_hanja: string;
  element: string;
  yin_yang: string;
};

export type SajuLunarDate = {
  year: number;
  month: number;
  day: number;
  is_leap_month: boolean;
};

export type SajuMessage = {
  code: string;
  message: string;
};

export type SajuElementDistribution = {
  basis: string;
  total_weight: number;
  weights: Record<string, number>;
  percentages: Record<string, number>;
};

export type SajuElementBalance = {
  surface: SajuElementDistribution;
  weighted: SajuElementDistribution;
  strongest: string[];
  weakest: string[];
  missing: string[];
  excessive: string[];
  deficient: string[];
  character_count: number;
};

export type SajuStrength = {
  score: number;
  level: string;
  deuk_ryeong: boolean;
  deuk_ji: boolean;
  deuk_se: boolean;
  group_weights: Record<string, number>;
  hour_known: boolean;
};

export type SajuInteraction = {
  category: string;
  name: string;
  positions: string[];
  characters: string[];
  result_element: string | null;
};

export type SajuSinsal = {
  code: string;
  name: string;
  kind: string;
  basis: string;
  positions: string[];
  tone: string;
};

export type SajuUsefulGodMethod = {
  method: string;
  status: string;
  primary_element: string | null;
  favorable_element: string | null;
  unfavorable_element: string | null;
  alternatives: string[];
  rationale_codes: string[];
};

export type SajuUsefulGod = {
  eokbu: SajuUsefulGodMethod;
  johu: SajuUsefulGodMethod;
  agreement: string;
  lucky_basis: string;
  lucky_elements: string[];
  caution_elements: string[];
};

export type SajuLuckPillar = {
  pillar: SajuPillar;
  stem_ten_god: SajuTenGod;
  branch_ten_god: SajuTenGod;
  twelve_stage: string;
  interactions: SajuInteraction[];
  element_roles: Record<string, string>;
};

export type SajuMajorLuckCycle = {
  order: number;
  start_age: number;
  end_age: number;
  start_date: string;
  end_date: string;
  luck: SajuLuckPillar;
};

export type SajuMajorLuck = {
  direction: string;
  days_to_jeol: number;
  start_age: number;
  start_age_precise: number;
  start_date: string;
  start_age_approximate: boolean;
  cycles: SajuMajorLuckCycle[];
};

export type SajuAnnualLuck = {
  year: number;
  age: number;
  starts_at: string;
  ends_at: string;
  luck: SajuLuckPillar;
};

export type SajuMonthlyLuck = {
  saju_year: number;
  order: number;
  jeol_name: string;
  starts_at: string;
  ends_at: string;
  luck: SajuLuckPillar;
};

export type SajuMonthlyLuckYear = {
  saju_year: number;
  months: SajuMonthlyLuck[];
};

export type SajuAgeBandOverlap = {
  order: number;
  pillar_name: string;
  overlap_years: number;
};

export type SajuAgeBand = {
  decade: number;
  age_from: number;
  age_to: number;
  date_from: string;
  date_to: string;
  timeline: string;
  major_luck_overlaps: SajuAgeBandOverlap[];
  dominant_cycle_order: number;
  /** 양력 연도(문자열 키) → 세운 간지 */
  annual_pillars: Record<string, string>;
  element_weights: Record<string, number>;
  favorable_years: number;
  caution_years: number;
  /** false 면 연령대 일부가 대운 계산 범위 밖이라 값을 표시하지 않습니다. */
  coverage_complete: boolean;
};

export type SajuElementAffinity = {
  element: string;
  relation_to_day_master: string;
  ten_god_group: string;
  role: string;
  partner_fit: string;
};

export type SajuLuckyInfo = {
  basis: string;
  elements: string[];
  colors: string[];
  directions: string[];
  numbers: number[];
  seasons: string[];
  tastes: string[];
};

// ---------- 규칙 기반 풀이(backend persona/reading, ChartReading 과 같은 구조) ----------
export type SajuReadingTone = "positive" | "neutral" | "caution";
export type SajuFieldCode = "love" | "wealth" | "career" | "business" | "health" | "relationships" | "study" | "travel";

export type SajuReading = {
  reading_version: string;
  personality: { headline: string; summary: string; strengths: string[]; cautions: string[] };
  lifetime: { summary: string; paragraphs: string[] };
  age_bands: { decade: number; available: boolean; lines: string[] }[];
  years: { year: number; summary: string; good_news: string[]; cautions: string[] }[];
  months: { saju_year: number; order: number; tone: SajuReadingTone; text: string }[];
  fields: { field: SajuFieldCode; summary: string; advice: string }[];
  affinities: { element: string; tone: SajuReadingTone; text: string }[];
  letter: { paragraphs: string[]; closing: string };
};

export type SajuChartResponse = {
  engine_version: string;
  analysis_version: string;
  calendar_type: SajuCalendarType;
  gender: SajuGender;
  solar_date: string;
  lunar_date: SajuLunarDate;
  birth_time: string | null;
  hour_known: boolean;
  zi_hour_rule: "unified" | "split";
  pillar_day_date: string;
  reference_date: string;
  day_master: SajuDayMaster;
  pillars: SajuPillarDetail[];
  elements: SajuElementBalance;
  strength: SajuStrength;
  interactions: SajuInteraction[];
  nobles: SajuSinsal[];
  sinsal: SajuSinsal[];
  useful_god: SajuUsefulGod;
  major_luck: SajuMajorLuck;
  current_major_luck_order: number | null;
  annual_luck: SajuAnnualLuck[];
  monthly_luck: SajuMonthlyLuckYear[];
  current_saju_year: number | null;
  age_bands: SajuAgeBand[];
  element_affinities: SajuElementAffinity[];
  lucky_info: SajuLuckyInfo;
  warnings: SajuMessage[];
  notes: SajuMessage[];
  reading: SajuReading;
};
