import type { ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import { HomeSearch } from "@/components/home-search";
import { Card } from "@/components/ui/card";
import seoulNight from "@/public/cctv-seoul-night.png";
import mugangAvatar from "@/public/mugang-avatar.jpg";
import titanicHero from "@/public/titanic-hero.jpg";

export default function HomePage() {
  return (
    <main className="flex flex-1 flex-col items-center px-6 pb-24">
      <section className="flex w-full max-w-xl flex-col items-center pt-16 text-center">
        <div aria-hidden="true" className="mb-10 w-40 overflow-hidden rounded-xl border-4 border-card shadow-xl">
          <Image src={mugangAvatar} alt="" sizes="160px" priority className="aspect-square h-auto w-full object-cover" />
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
      </section>

      <section className="mt-28 flex w-full max-w-6xl flex-col items-center">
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

        {/* PC 3열, 태블릿 2열, 모바일 1열. 서비스가 늘어나면 자동으로 다음 줄에 배치되고 모든 줄의 높이가 같습니다. */}
        <ul className="grid w-full auto-rows-fr grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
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
                className="h-full w-full object-cover"
              />
            }
          />
          <FeatureCard
            href="/saju"
            category="AI 자연어"
            title="만수도령의 사주방 · AI 운세 해석"
            description="생년월일시를 바꿔 12궁 명반이 어떻게 달라지는지 살펴보고, AI가 각 궁의 의미를 풀이해 줘요."
            tags={["생년월일시", "12궁 명반", "AI 해석"]}
            media={
              <div className="h-full w-full bg-gradient-to-br from-[#120f22] via-[#2a2046] to-[#3a2a52] p-3">
                {/* 원본 비율(1312×1199)을 유지하고 잘리지 않도록 object-contain 으로 배치합니다. */}
                <Image
                  src="/images/mansu-doryeong.webp"
                  alt="갓을 쓰고 보라색 한복을 입은 하얀 강아지 만수도령"
                  width={1312}
                  height={1199}
                  sizes={CARD_IMAGE_SIZES}
                  className="h-full w-full object-contain"
                />
              </div>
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
                className="h-full w-full object-cover object-left [image-rendering:pixelated]"
              />
            }
          />
        </ul>
      </section>
    </main>
  );
}

// 카드 이미지 표시 폭: 모바일 1열, 태블릿 2열, PC 3열(최대 폭 72rem 기준)
const CARD_IMAGE_SIZES = "(min-width: 1024px) 368px, (min-width: 768px) 50vw, 100vw";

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
