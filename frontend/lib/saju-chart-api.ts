import { api } from "@/lib/api";
import type { SajuChartRequest, SajuChartResponse } from "@/lib/saju-chart-types";

/** 사주 명식 계산(POST /saju/chart). 출생 정보는 백엔드에서 계산에만 쓰이고 저장되지 않습니다. */
export function createSajuChart(request: SajuChartRequest): Promise<SajuChartResponse> {
  return api<SajuChartResponse>("/saju/chart", request);
}
