import { CctvGeocoding } from "@/components/cctv-geocoding";
import Image from "next/image";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { CctvContent } from "@/components/cctv-content";
import { CctvArchitecture, CctvPatterns } from "@/components/cctv-guide";
import { Button } from "@/components/ui/button";
import seoulNight from "@/public/cctv-seoul-night.png";

export default function CctvPage() {
  return (
    <div className="flex-1 bg-background text-foreground">
      <div className="mx-auto w-full max-w-6xl px-4 pt-4 pb-16 sm:px-6 sm:pt-6 lg:px-8">
        <Button asChild variant="ghost" size="sm" className="-ml-2">
          <Link href="/">
            <ArrowLeft aria-hidden="true" />
            메인으로
          </Link>
        </Button>
        <section
          aria-label="CCTV 프로젝트 대표 이미지"
          className="relative mt-4 h-44 overflow-hidden border-2 border-foreground/80 shadow-[4px_4px_0_0_oklch(0.7_0.15_295/0.7)] sm:h-auto sm:aspect-[10/3]"
        >
          <Image
            src={seoulNight}
            alt="남산타워와 한강, 도심 불빛이 보이는 서울 야경을 CCTV가 비추는 픽셀아트"
            fill
            priority
            sizes="(max-width: 1200px) 100vw, 1152px"
            className="object-cover object-left [image-rendering:pixelated] sm:object-center"
          />
        </section>
        <CctvContent geocoding={<CctvGeocoding />} architecture={<CctvArchitecture />} patterns={<CctvPatterns />} />
      </div>
    </div>
  );
}
