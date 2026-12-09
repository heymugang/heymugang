import Image from "next/image";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { TitanicContent } from "@/components/titanic-content";
import { Button } from "@/components/ui/button";
import titanicHero from "@/public/titanic-hero.jpg";

export default function TitanicPage() {
  return (
    <div className="flex-1 bg-background p-6 text-foreground">
      <Button asChild variant="ghost" size="sm">
        <Link href="/">
          <ArrowLeft aria-hidden="true" />
          메인으로
        </Link>
      </Button>
      <section aria-label="타이타닉 대표 이미지" className="mx-auto mt-6 max-w-6xl">
        <Image
          src={titanicHero}
          alt="노을이 비치는 바다 위의 타이타닉호"
          sizes="(max-width: 1200px) 100vw, 1152px"
          priority
          className="block h-auto w-full"
        />
      </section>
      <TitanicContent />
    </div>
  );
}
