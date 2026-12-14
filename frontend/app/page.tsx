import type { ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import { ArrowRight, MoonStar } from "lucide-react";
import { HomeSearch } from "@/components/home-search";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import mugangAvatar from "@/public/mugang-avatar.jpg";
import titanicHero from "@/public/titanic-hero.jpg";

export default function HomePage() {
  return (
    <main className="flex flex-1 flex-col items-center px-6 pb-24">
      <section className="flex w-full max-w-xl flex-col items-center pt-16 text-center">
        <div aria-hidden="true" className="relative mb-10 flex h-40 w-80 items-center justify-center sm:w-96">
          <div className="absolute left-0 top-6 w-40 -rotate-6 overflow-hidden rounded-xl border-4 border-card shadow-lg sm:w-48">
            <Image src={titanicHero} alt="" sizes="192px" className="aspect-[4/3] h-auto w-full object-cover" />
          </div>
          <div className="absolute right-0 top-6 flex aspect-[4/3] w-40 rotate-6 items-center justify-center overflow-hidden rounded-xl border-4 border-card bg-gradient-to-br from-indigo-950 via-violet-900 to-rose-900 shadow-lg sm:w-48">
            <MoonStar className="size-12 text-amber-200" />
          </div>
          <div className="relative z-10 w-40 overflow-hidden rounded-xl border-4 border-card shadow-xl">
            <Image src={mugangAvatar} alt="" sizes="160px" priority className="aspect-square h-auto w-full object-cover" />
          </div>
        </div>

        <h1 className="mb-3 text-4xl font-bold italic tracking-tight sm:text-5xl">heymugang</h1>
        <p className="mb-6 max-w-xs text-sm text-muted-foreground">
          An all-in-one AI playground for data, predictions, and fortunes.
        </p>
        <p className="mb-1 text-base font-semibold">궁금한 건 바로 묻고, 데이터로 확인해 보세요.</p>
        <p className="mb-8 text-sm text-muted-foreground">
          타이타닉 생존 예측부터 사주 풀이까지, 헤이무강이 함께 분석해 드려요.
        </p>

        <HomeSearch />

        <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
          <h4 className="m-0 text-sm font-medium">Quiz 01. 타이타닉호에 탄 승객은 총 몇 명인가요?</h4>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="whitespace-nowrap border-foreground/70 shadow-none"
          >
            정답 확인
          </Button>
        </div>
      </section>

      <section className="mt-28 flex w-full max-w-3xl flex-col items-center">
        <div className="mb-10 flex items-center gap-4">
          <Image
            src={mugangAvatar}
            alt="헤이무강 캐릭터"
            sizes="80px"
            className="size-16 rounded-full border-2 border-card object-cover shadow-md sm:size-20"
          />
          <div>
            <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">헤이무강이 할 수 있는 일</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              카드를 선택하면 예시 데이터로 바로 체험할 수 있어요.
            </p>
          </div>
        </div>

        <div className="grid w-full gap-6 sm:grid-cols-2">
          <FeatureCard
            href="/titanic"
            category="머신러닝"
            title="타이타닉 전략패턴"
            description="타이타닉 승객의 정보를 바꿔 생존 여부를 예측하고, 머신러닝 모델별 정확도를 비교해 보세요."
            tags={["승객 데이터", "생존 예측", "모델 비교"]}
            media={
              <Image
                src={titanicHero}
                alt="노을 진 바다 위의 타이타닉호"
                sizes="(max-width: 640px) 100vw, 384px"
                className="h-full w-full object-cover"
              />
            }
          />
          <FeatureCard
            href="/saju"
            category="AI 자연어"
            title="사주한입 · AI 운세 해석"
            description="생년월일시를 바꿔 12궁 명반이 어떻게 달라지는지 살펴보고, AI가 각 궁의 의미를 풀이해 줘요."
            tags={["생년월일시", "12궁 명반", "AI 해석"]}
            media={
              <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-indigo-950 via-violet-900 to-rose-900">
                <MoonStar className="size-16 text-amber-200" aria-hidden="true" />
              </div>
            }
          />
        </div>
      </section>
    </main>
  );
}

type FeatureCardProps = {
  href: string;
  category: string;
  title: string;
  description: string;
  tags: string[];
  media: ReactNode;
};

function FeatureCard({ href, category, title, description, tags, media }: FeatureCardProps) {
  return (
    <Card className="gap-0 py-0 transition-shadow hover:shadow-lg">
      <div className="aspect-[16/9] overflow-hidden">{media}</div>
      <div className="flex flex-1 flex-col p-5">
        <p className="mb-2 text-center text-xs text-muted-foreground">
          <span className="font-semibold text-foreground">{category}</span> · 실습 프로젝트
        </p>
        <h3 className="mb-2 text-center text-lg font-bold">{title}</h3>
        <p className="mb-4 text-sm text-muted-foreground">{description}</p>
        <ul className="mb-8 flex flex-wrap gap-1.5">
          {tags.map((tag) => (
            <li key={tag} className="rounded-md border px-2 py-0.5 text-xs text-muted-foreground">
              {tag}
            </li>
          ))}
        </ul>
        <Link
          href={href}
          className="mt-auto inline-flex items-center gap-1 self-start text-sm font-semibold underline underline-offset-4"
        >
          프로젝트 상세보기
          <ArrowRight className="size-4" aria-hidden="true" />
        </Link>
      </div>
    </Card>
  );
}
