import type { Metadata } from "next";
import Image, { type StaticImageData } from "next/image";
import Link from "next/link";
import { ChevronRight } from "lucide-react";
import { TopicHeader } from "@/components/topic-header";
import saju from "@/public/images/mansu-doryeong.webp";
import aiPersonality from "@/public/images/mansu/ai-personality.webp";
import career from "@/public/images/mansu/career.webp";
import compatibility from "@/public/images/mansu/compatibility.webp";
import dream from "@/public/images/mansu/dream.webp";
import horoscope from "@/public/images/mansu/horoscope.webp";
import numerology from "@/public/images/mansu/numerology.webp";
import personality from "@/public/images/mansu/personality.webp";
import tarot from "@/public/images/mansu/tarot.webp";

export const metadata: Metadata = { title: "AI로 나를 알아가기 | 헤이무강" };

type Service = {
  title: string;
  image: StaticImageData;
  /** 없으면 아직 구현되지 않은 서비스라 "준비 중"으로 표시합니다. */
  href?: string;
};

const SERVICES: Service[] = [
  { title: "사주팔자", image: saju, href: "/saju" },
  { title: "성격 유형 검사", image: personality },
  { title: "AI 타로", image: tarot },
  { title: "AI 궁합", image: compatibility },
  { title: "꿈 해몽", image: dream },
  { title: "수비학", image: numerology },
  { title: "별자리 운세", image: horoscope },
  { title: "직업 유형 검사", image: career },
  { title: "AI 성격 탐색", image: aiPersonality },
];

export default function SelfDiscoveryPage() {
  return (
    <main className="mx-auto w-full max-w-[88rem] flex-1 px-5 pt-4 pb-16 sm:px-8">
      <TopicHeader title="AI로 나를 알아가기" />
      <ul className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
        {SERVICES.map((service, index) => (
          <li key={service.title}>
            <ServiceCard {...service} eager={index < 3} />
          </li>
        ))}
      </ul>
    </main>
  );
}

// 만수 그림이 밤 장면이라 카드 안쪽은 라이트 모드에서도 어두운 보라색을 유지합니다.
const cardClass =
  "relative block aspect-[448/275] overflow-hidden rounded-3xl border-2 border-[#7d5a94] bg-linear-to-b from-[#33203f] to-[#51305f] text-[#fff3ea] shadow-lg";
const pillClass = "mt-3 inline-flex items-center gap-1 rounded-full px-4 py-1.5 text-sm font-semibold";

function ServiceCard({ title, image, href, eager }: Service & { eager: boolean }) {
  const content = (
    <>
      <Image
        src={image}
        alt=""
        loading={eager ? "eager" : "lazy"}
        sizes="(min-width: 1024px) 23vw, (min-width: 768px) 35vw, 70vw"
        className="absolute right-0 bottom-0 h-full w-auto max-w-none"
      />
      <div className="absolute top-[17%] left-[6%]">
        <h2 className="text-lg font-bold drop-shadow-[0_2px_3px_rgba(30,15,45,0.9)] sm:text-xl xl:text-2xl">{title}</h2>
        {href ? (
          <span className={`${pillClass} bg-[#f8b9ee] text-[#3a1f4a]`}>
            시작하기
            <ChevronRight className="size-4" aria-hidden="true" />
          </span>
        ) : (
          <span className={`${pillClass} border border-[#9a78ad] bg-[#51365f]/90 text-[#e9d8ee]`}>준비 중</span>
        )}
      </div>
    </>
  );

  if (!href) return <div className={cardClass}>{content}</div>;
  return (
    <Link
      href={href}
      className={`${cardClass} transition duration-200 outline-none hover:-translate-y-1 hover:border-[#f3b4e4] focus-visible:ring-3 focus-visible:ring-ring motion-reduce:transition-none motion-reduce:hover:translate-y-0`}
    >
      {content}
    </Link>
  );
}
