import type { Metadata } from "next";
import { GoogleCallback } from "@/components/google-callback";

// Google 로그인 뒤 돌아오는 주소: 검색에 올리지 않고, 주소(인증 코드)를 다른 사이트로 넘기지 않습니다.
export const metadata: Metadata = {
  title: "멤버십 로그인 | 헤이무강",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export default function AuthCallbackPage() {
  return <GoogleCallback />;
}
