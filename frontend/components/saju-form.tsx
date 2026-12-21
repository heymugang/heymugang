"use client";

import { useState, type FormEvent } from "react";
import Image from "next/image";
import { BirthDateInput } from "@/components/birth-date-input";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";

// GET /saju/lunar-calendar 응답 타입: backend/launcher/saju/model/saju_model.py 의 LunarCalendarInfo 와 키가 같아야 합니다.
type LunarCalendarInfo = {
  solar_date: string;
  lunar_year: number;
  lunar_month: number;
  lunar_day: number;
  is_leap_month: boolean;
  year_ganji: string;
  month_ganji: string;
  day_ganji: string;
  weekday: string;
};

// 포인트 색: 라벤더(#cdb8f0 계열), 크림(#fbf3e2 계열), 은은한 금빛(#d9b45a 계열)
const inputClass =
  "h-10 border-violet-300/70 bg-white/80 focus-visible:border-violet-400 focus-visible:ring-violet-400/30 dark:border-violet-300/25 dark:bg-[#151226]/70 dark:focus-visible:border-violet-300";
const selectClass =
  "h-10 w-full rounded-md border border-violet-300/70 bg-white/80 px-2.5 text-sm text-foreground outline-none focus-visible:border-violet-400 focus-visible:ring-3 focus-visible:ring-violet-400/30 dark:border-violet-300/25 dark:bg-[#151226]/70 dark:focus-visible:border-violet-300";
// 생년월일 분할 입력 묶음: 입력창(inputClass)과 같은 모양, 안쪽 칸에 포커스가 있으면 테두리 강조
const birthDateGroupClass =
  "h-10 rounded-lg border border-violet-300/70 bg-white/80 pr-1.5 pl-2.5 text-base transition-colors md:text-sm focus-within:border-violet-400 focus-within:ring-3 focus-within:ring-violet-400/30 has-[[aria-invalid=true]]:border-red-400 dark:border-violet-300/25 dark:bg-[#151226]/70 dark:focus-within:border-violet-300";
const fieldClass = "grid min-w-0 gap-y-2";
const labelClass = "text-[#4b3a6b] dark:text-[#e9dcff]";

export function SajuForm() {
  const [birthTimeUnknown, setBirthTimeUnknown] = useState(false);
  const [lunarInfo, setLunarInfo] = useState<LunarCalendarInfo | null>(null);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  function resetResult() {
    setLunarInfo(null);
    setMessage("");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const birthDate = String(form.get("birthDate") ?? "");
    resetResult();
    if (form.get("calendar") === "lunar") {
      setMessage("음력 생년월일 조회는 아직 지원하지 않아요. 양력으로 입력해 주세요.");
      return;
    }

    setLoading(true);
    try {
      const info = await api<LunarCalendarInfo>(
        `/saju/lunar-calendar?birth_date=${encodeURIComponent(birthDate)}`,
      );
      setLunarInfo(info);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "음력 정보를 불러오지 못했습니다.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="flex-1 bg-gradient-to-b from-[#fbf3e2] via-[#f6efff] to-[#efe6fb] px-4 py-8 sm:px-6 sm:py-10 dark:from-[#120f22] dark:via-[#1a1530] dark:to-[#221a38]">
      <div className="mx-auto flex w-full max-w-xl flex-col items-center">
        <p className="text-xs font-semibold tracking-[0.2em] text-[#a8842f] dark:text-[#e3c272]">AI 운세 해석</p>
        <h1 className="mt-1 text-center text-2xl font-bold tracking-tight text-[#3b2c5a] sm:text-3xl dark:text-[#fbf3e2]">
          만수도령의 사주방
        </h1>

        <div className="relative mt-4 w-full max-w-[17rem] sm:max-w-[22rem]">
          <span
            aria-hidden="true"
            className="absolute inset-x-[8%] top-[10%] bottom-[18%] rounded-full bg-[radial-gradient(closest-side,rgba(227,194,114,0.35),rgba(205,184,240,0.25)_55%,transparent)] blur-2xl"
          />
          <Image
            src="/images/mansu-doryeong.webp"
            alt="갓을 쓰고 보라색 한복을 입은 하얀 강아지 만수도령이 책상에 사주책을 펼쳐 놓은 모습"
            width={1312}
            height={1199}
            priority
            sizes="(min-width: 640px) 352px, 272px"
            className="relative h-auto w-full drop-shadow-[0_10px_24px_rgba(20,12,40,0.35)]"
          />
        </div>

        <div className="relative mt-3 w-full max-w-sm rounded-2xl border border-[#d9b45a]/50 bg-[#fffaf0] px-5 py-3 text-center shadow-[0_6px_20px_-8px_rgba(120,90,170,0.35)] dark:border-[#e3c272]/35 dark:bg-[#2a2242]">
          <span
            aria-hidden="true"
            className="absolute -top-[7px] left-1/2 size-3 -translate-x-1/2 rotate-45 border-t border-l border-[#d9b45a]/50 bg-[#fffaf0] dark:border-[#e3c272]/35 dark:bg-[#2a2242]"
          />
          <p className="text-sm font-medium break-keep text-[#4b3a6b] sm:text-base dark:text-[#f3e9d2]">
            어서 오시개! 그대의 운명을 살펴봐 주겠네.
          </p>
        </div>

        <Card className="mt-6 w-full gap-0 border-t-2 border-t-[#d9b45a]/70 bg-white/85 p-5 ring-violet-300/50 sm:p-6 dark:border-t-[#e3c272]/50 dark:bg-[#1c1730]/85 dark:ring-violet-300/20">
          <form onSubmit={handleSubmit} onChange={resetResult} className="grid gap-5">
            <div className={fieldClass}>
              <Label htmlFor="saju-name" className={labelClass}>이름</Label>
              <Input id="saju-name" name="name" autoComplete="name" className={inputClass} required />
            </div>
            <div className="grid grid-cols-1 items-start gap-x-4 gap-y-5 sm:grid-cols-2">
              <div className={fieldClass}>
                <Label id="saju-birth-date-label" htmlFor="saju-birth-date" className={labelClass}>생년월일</Label>
                <BirthDateInput
                  id="saju-birth-date"
                  name="birthDate"
                  labelId="saju-birth-date-label"
                  className={birthDateGroupClass}
                />
              </div>
              <div className={fieldClass}>
                <Label htmlFor="saju-birth-time" className={labelClass}>태어난 시간</Label>
                <div className="flex items-center gap-3">
                  <Input
                    id="saju-birth-time"
                    name="birthTime"
                    type="time"
                    disabled={birthTimeUnknown}
                    required={!birthTimeUnknown}
                    className={`${inputClass} flex-1`}
                  />
                  <Label htmlFor="saju-birth-time-unknown" className={`shrink-0 whitespace-nowrap ${labelClass}`}>
                    <input
                      id="saju-birth-time-unknown"
                      name="birthTimeUnknown"
                      type="checkbox"
                      checked={birthTimeUnknown}
                      onChange={(event) => setBirthTimeUnknown(event.target.checked)}
                      className="size-4 accent-violet-400"
                    />
                    모름
                  </Label>
                </div>
              </div>
              <div className={fieldClass}>
                <Label htmlFor="saju-calendar" className={labelClass}>양력/음력</Label>
                <select id="saju-calendar" name="calendar" className={selectClass}>
                  <option value="solar">양력</option>
                  <option value="lunar">음력</option>
                </select>
              </div>
              <div className={fieldClass}>
                <Label htmlFor="saju-gender" className={labelClass}>성별</Label>
                <select id="saju-gender" name="gender" className={selectClass} defaultValue="" required>
                  <option value="" disabled>선택</option>
                  <option value="female">여성</option>
                  <option value="male">남성</option>
                </select>
              </div>
            </div>
            <Button
              type="submit"
              disabled={loading}
              className="h-11 border border-[#d9b45a]/60 bg-gradient-to-r from-[#c9b2f2] to-[#b59be8] text-base font-semibold text-[#2a1f3d] shadow-[0_6px_18px_-6px_rgba(150,110,220,0.6)] hover:from-[#d6c3f6] hover:to-[#c2aaee] dark:border-[#e3c272]/50"
            >
              {loading ? "조회 중…" : "만수도령에게 사주 보기"}
            </Button>
            {message && (
              <p role="status" className="rounded-lg bg-violet-100/70 px-3 py-2 text-sm text-[#4b3a6b] dark:bg-violet-300/10 dark:text-[#e9dcff]">
                {message}
              </p>
            )}
            {lunarInfo && (
              <section
                aria-label="음력 및 간지 정보"
                className="grid gap-3 rounded-xl border border-[#d9b45a]/45 bg-[#fffaf0]/80 p-4 dark:border-[#e3c272]/30 dark:bg-[#151226]/60"
              >
                <div>
                  <p className="text-xs font-medium text-[#a8842f] dark:text-[#e3c272]">음력 생년월일</p>
                  <p className="mt-0.5 text-base font-semibold text-[#3b2c5a] dark:text-[#fbf3e2]">
                    {lunarInfo.lunar_year}년 {lunarInfo.lunar_month}월 {lunarInfo.lunar_day}일
                    <span className="ml-1.5 text-sm font-normal text-muted-foreground">
                      ({lunarInfo.is_leap_month ? "윤달" : "평달"} · 양력 {lunarInfo.solar_date}{" "}
                      {lunarInfo.weekday}요일)
                    </span>
                  </p>
                </div>
                <dl className="grid grid-cols-1 gap-2 text-center min-[400px]:grid-cols-3">
                  {[
                    { label: "연주 (세차)", value: lunarInfo.year_ganji },
                    { label: "월주 (월건)", value: lunarInfo.month_ganji || "윤달 (월건 없음)" },
                    { label: "일주 (일진)", value: lunarInfo.day_ganji },
                  ].map((item) => (
                    <div key={item.label} className="rounded-lg bg-violet-100/80 px-2 py-3 dark:bg-violet-300/10">
                      <dt className="text-xs text-[#6b5a8c] dark:text-[#cdb8f0]">{item.label}</dt>
                      <dd className="mt-1 text-sm font-semibold text-[#3b2c5a] dark:text-[#fbf3e2]">{item.value}</dd>
                    </div>
                  ))}
                </dl>
              </section>
            )}
          </form>
        </Card>
      </div>
    </main>
  );
}
