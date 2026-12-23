import type { Metadata } from "next";
import type { ReactNode } from "react";

// 초대 메일 링크로 여는 개인용 페이지: 검색 엔진에 올리지 않고, 다른 사이트로 주소(Referer)를 넘기지 않습니다.
export const metadata: Metadata = {
  title: "비밀번호 설정 | 헤이무강",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export default function SetPasswordLayout({ children }: { children: ReactNode }) {
  return children;
}
