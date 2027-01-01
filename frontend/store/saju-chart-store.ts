import { create } from "zustand";
import type { SajuChartResponse } from "@/lib/saju-chart-types";

// 입력 화면(/saju) → 결과 화면(/saju/result)으로 계산 결과를 넘기는 메모리 전용 저장소.
// 출생 정보가 담긴 결과라 브라우저 저장소나 쿠키에 저장하지 않습니다(새로고침하면 사라짐).
type SajuChartState = {
  chart: SajuChartResponse | null;
  /** 화면 인사말에만 쓰는 이름(백엔드로 보내지 않음) */
  name: string;
  setResult: (chart: SajuChartResponse, name: string) => void;
  clear: () => void;
};

export const useSajuChartStore = create<SajuChartState>((set) => ({
  chart: null,
  name: "",
  setResult: (chart, name) => set({ chart, name }),
  clear: () => set({ chart: null, name: "" }),
}));
