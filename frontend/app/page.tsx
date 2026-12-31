import Image, { type StaticImageData } from "next/image";
import Link from "next/link";
import cardChat from "@/public/images/home/card-chat.webp";
import cardData from "@/public/images/home/card-data.webp";
import cardSelfDiscovery from "@/public/images/home/card-self-discovery.webp";
import hero from "@/public/images/home/hero.webp";
import logo from "@/public/images/home/logo.webp";

const TOPICS: { href: string; title: string; image: StaticImageData }[] = [
  { href: "/self-discovery", title: "AI로 나를 알아가기", image: cardSelfDiscovery },
  { href: "/data", title: "데이터로 세상 읽기", image: cardData },
  { href: "/chat", title: "AI와 대화하기", image: cardChat },
];

export default function HomePage() {
  return (
    <main className="flex-1 pb-16">
      {/* PC는 배경 원본 비율 그대로 전체 폭, 태블릿·모바일은 높이를 고정하고 가운데 인물 중심으로 자릅니다. */}
      <section className="relative h-[26rem] w-full overflow-hidden lg:aspect-[1983/793] lg:h-auto">
        <Image
          src={hero}
          alt="벚꽃이 핀 한강변에서 강아지를 안고 앉아 있는 헤이무강 캐릭터 픽셀아트"
          fill
          preload
          sizes="(min-width: 1024px) 100vw, 1040px"
          className="object-cover object-[49%_50%]"
        />
        <div
          aria-hidden="true"
          className="absolute inset-x-0 bottom-0 h-2/5 bg-linear-to-b from-transparent via-background/55 via-55% to-background"
        />
        <h1 className="absolute top-[80%] left-1/2 w-[min(72%,19rem)] -translate-x-1/2 -translate-y-1/2 lg:w-[28%]">
          <Image
            src={logo}
            alt="heymugang"
            preload
            sizes="(min-width: 1024px) 28vw, 304px"
            className="h-auto w-full drop-shadow-[0_4px_10px_rgba(70,35,100,0.45)]"
          />
        </h1>
      </section>

      <nav aria-label="주제별 메뉴" className="mx-auto mt-4 w-full max-w-[82rem] px-5 sm:px-8 lg:mt-0">
        <ul className="grid grid-cols-1 gap-5 md:grid-cols-3 lg:gap-6">
          {TOPICS.map((topic) => (
            <li key={topic.href}>
              <Link
                href={topic.href}
                className="relative block aspect-[439/185] overflow-hidden rounded-3xl border-2 border-[#8d6a9f] shadow-lg transition duration-200 outline-none hover:-translate-y-1 hover:border-[#f3b4e4] focus-visible:ring-3 focus-visible:ring-ring motion-reduce:transition-none motion-reduce:hover:translate-y-0"
              >
                <Image
                  src={topic.image}
                  alt=""
                  fill
                  sizes="(min-width: 1280px) 400px, (min-width: 768px) 33vw, 100vw"
                  className="object-cover [image-rendering:pixelated]"
                />
                <span className="absolute top-[9%] left-[17%] text-xl font-bold text-[#fff3ea] drop-shadow-[0_2px_2px_rgba(40,20,55,0.8)] md:text-sm lg:text-xl xl:text-[22px]">
                  {topic.title}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </main>
  );
}
