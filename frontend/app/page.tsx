import { HomeSearch } from "@/components/home-search";
import { Button } from "@/components/ui/button";

export default function HomePage() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center px-6 pb-24">
      <div className="flex w-full max-w-xl flex-col items-center">
        <div
          aria-label="대표 이미지 자리표시자"
          className="mb-6 flex aspect-[16/10] w-64 items-center justify-center overflow-hidden rounded-sm border border-foreground/70 bg-background sm:w-72"
        >
          <svg
            viewBox="0 0 288 180"
            className="h-full w-full text-foreground/60"
            aria-hidden="true"
          >
            <line x1="0" y1="0" x2="288" y2="180" stroke="currentColor" strokeWidth="1.25" />
            <line x1="288" y1="0" x2="0" y2="180" stroke="currentColor" strokeWidth="1.25" />
          </svg>
        </div>

        <div className="mb-6 flex flex-wrap items-center justify-center gap-2 text-center">
          <h4 className="m-0 text-sm font-medium sm:text-base">
            Quiz 01. 타이타닉호에 탄 승객은 총 몇 명인가요?
          </h4>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="whitespace-nowrap border-foreground/70 shadow-none"
          >
            정답 확인
          </Button>
        </div>

        <h1 className="mb-7 text-3xl font-bold italic tracking-tight sm:text-4xl">
          heymugang
        </h1>

        <HomeSearch />
      </div>
    </main>
  );
}
