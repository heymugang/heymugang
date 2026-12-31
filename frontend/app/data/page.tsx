import type { Metadata } from "next";
import type { ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import { TopicHeader } from "@/components/topic-header";
import { Card } from "@/components/ui/card";
import seoulNight from "@/public/cctv-seoul-night.png";
import titanicHero from "@/public/titanic-hero.jpg";

export const metadata: Metadata = { title: "데이터로 세상 읽기 | 헤이무강" };

export default function DataPage() {
  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-5 pt-4 pb-16 sm:px-8">
      <TopicHeader title="데이터로 세상 읽기" />
      <ul className="grid w-full auto-rows-fr grid-cols-1 gap-6 md:grid-cols-2">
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
              sizes={CARD_IMAGE_SIZES}
              loading="eager"
              className="h-full w-full object-cover"
            />
          }
        />
        <FeatureCard
          href="/cctv"
          category="최적화"
          title="서울시 CCTV 배분 추천"
          description="자치구별 범죄·인구·CCTV 데이터로 치안 수요를 계산하고, 5가지 알고리즘으로 CCTV 1,000대를 나눠 보세요."
          tags={["공공데이터", "치안 수요 점수", "정수계획법"]}
          media={
            <Image
              src={seoulNight}
              alt="남산타워와 한강이 보이는 서울 야경을 CCTV가 비추는 픽셀아트"
              sizes={CARD_IMAGE_SIZES}
              loading="eager"
              className="h-full w-full object-cover object-left [image-rendering:pixelated]"
            />
          }
        />
      </ul>
    </main>
  );
}

// 카드 이미지 표시 폭: 모바일 1열, 태블릿·PC 2열(최대 폭 64rem 기준)
const CARD_IMAGE_SIZES = "(min-width: 1024px) 470px, (min-width: 768px) 50vw, 100vw";

type FeatureCardProps = {
  href: string;
  category: string;
  title: string;
  description: string;
  tags: string[];
  media: ReactNode;
};

// 카드 전체가 서비스 페이지로 가는 링크입니다.
function FeatureCard({ href, category, title, description, tags, media }: FeatureCardProps) {
  return (
    <li className="h-full">
      <Link
        href={href}
        className="group block h-full rounded-xl outline-none focus-visible:ring-3 focus-visible:ring-violet-400/50"
      >
        <Card className="h-full gap-0 py-0 transition duration-200 ease-out group-hover:-translate-y-1 group-hover:shadow-lg group-hover:ring-violet-400/50 group-focus-visible:ring-violet-400/50 motion-reduce:transition-none motion-reduce:group-hover:translate-y-0">
          <div className="aspect-[16/9] shrink-0 overflow-hidden">{media}</div>
          <div className="flex flex-1 flex-col p-5">
            <p className="mb-2 text-center text-xs text-muted-foreground">
              <span className="font-semibold text-foreground">{category}</span> · 실습 프로젝트
            </p>
            <h3 className="mb-2 text-center text-lg font-bold">{title}</h3>
            <p className="mb-4 text-sm text-muted-foreground">{description}</p>
            <ul className="mt-auto flex flex-wrap gap-1.5">
              {tags.map((tag) => (
                <li key={tag} className="rounded-md border px-2 py-0.5 text-xs text-muted-foreground">
                  {tag}
                </li>
              ))}
            </ul>
          </div>
        </Card>
      </Link>
    </li>
  );
}
