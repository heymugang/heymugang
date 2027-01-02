import type { Metadata } from "next";
import { SajuResultPage } from "@/components/saju/saju-result-page";

export const metadata: Metadata = { title: "만수도령의 사주 풀이 | 헤이무강" };

export default function SajuResultRoute() {
  return <SajuResultPage />;
}
