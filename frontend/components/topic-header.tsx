import Link from "next/link";
import { ArrowLeft } from "lucide-react";

// 홈의 주제별 메뉴에서 들어온 화면의 제목 줄(뒤로 가기 + 제목)
export function TopicHeader({ title }: { title: string }) {
  return (
    <div className="mb-6 flex items-center gap-3">
      <Link
        href="/"
        aria-label="홈으로 돌아가기"
        className="flex size-10 items-center justify-center rounded-full transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring"
      >
        <ArrowLeft className="size-6" aria-hidden="true" />
      </Link>
      <h1 className="text-2xl font-bold sm:text-3xl">{title}</h1>
    </div>
  );
}
