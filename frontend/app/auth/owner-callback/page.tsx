import type { Metadata } from "next";
import { OwnerAccessCallback } from "@/components/owner-access-callback";

// Cloudflare 추가 인증 뒤 돌아오는 주소: 검색에 올리지 않고, 주소(인증 코드)를 다른 사이트로 넘기지 않습니다.
export const metadata: Metadata = {
  title: "최고관리자 추가 인증 | 헤이무강",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export default function OwnerCallbackPage() {
  return <OwnerAccessCallback />;
}
