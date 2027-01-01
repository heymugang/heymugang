"use client";

import { useState, type FormEvent } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { LockKeyhole, Sparkles } from "lucide-react";
import { BirthDateInput } from "@/components/birth-date-input";
import { CloudDivider, SajuFrame } from "@/components/saju/saju-ornaments";
import { Mountains, Pavilion, PlumBranch } from "@/components/saju/saju-scenery";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/lib/api";
import { createSajuChart } from "@/lib/saju-chart-api";
import type { SajuCalendarType, SajuGender } from "@/lib/saju-chart-types";
import { GOLD_TEXT, IVORY_TEXT, LAVENDER_TEXT, MUTED_TEXT, SAJU_BACKGROUND, SERIF } from "@/lib/saju-theme";
import { useSajuChartStore } from "@/store/saju-chart-store";

// 사주방 입력 칸: 남보라 바탕 + 금빛 테두리(다크 모드 기본 스타일도 덮어씁니다)
const inputClass =
  "h-11 border-[#d9b45a]/30 bg-[#0f0b22]/80 text-[#f7efdc] placeholder:text-[#a99cc9]/60 focus-visible:border-[#e3c272] focus-visible:ring-[#e3c272]/25 dark:border-[#d9b45a]/30 dark:bg-[#0f0b22]/80 disabled:opacity-40";
const selectClass =
  "h-11 w-full rounded-md border border-[#d9b45a]/30 bg-[#0f0b22] px-3 text-sm text-[#f7efdc] outline-none focus-visible:border-[#e3c272] focus-visible:ring-3 focus-visible:ring-[#e3c272]/25";
const birthDateGroupClass =
  "h-11 rounded-lg border border-[#d9b45a]/30 bg-[#0f0b22]/80 pr-1.5 pl-3 text-base text-[#f7efdc] transition-colors md:text-sm focus-within:border-[#e3c272] focus-within:ring-3 focus-within:ring-[#e3c272]/25 has-[[aria-invalid=true]]:border-red-400";
const fieldClass = "grid min-w-0 gap-y-2";
const labelClass = "text-[#e9dcff]";
const checkLabelClass = `shrink-0 whitespace-nowrap ${labelClass}`;

export function SajuForm() {
  const router = useRouter();
  const setResult = useSajuChartStore((state) => state.setResult);
  const [birthTimeUnknown, setBirthTimeUnknown] = useState(false);
  const [calendar, setCalendar] = useState<SajuCalendarType>("solar");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const [year, month, day] = String(form.get("birthDate") ?? "").split("-").map(Number);
    const birthTime = String(form.get("birthTime") ?? "");
    setMessage("");
    setLoading(true);
    try {
      const result = await createSajuChart({
        calendar_type: calendar,
        birth_year: year,
        birth_month: month,
        birth_day: day,
        birth_time: birthTimeUnknown || !birthTime ? null : birthTime,
        is_leap_month: calendar === "lunar" && form.get("isLeapMonth") === "on",
        gender: String(form.get("gender")) as SajuGender,
      });
      // 이름은 화면 인사말에만 쓰고 백엔드로 보내지 않습니다. 결과는 메모리에만 두고 결과 화면으로 넘어갑니다.
      setResult(result, String(form.get("name") ?? "").trim());
      router.push("/saju/result");
    } catch (error) {
      if (error instanceof ApiError && error.status === 422) {
        setMessage("입력한 정보를 다시 확인해 주세요.");
      } else {
        setMessage(error instanceof Error ? error.message : "사주를 계산하지 못했습니다.");
      }
      setLoading(false);
    }
  }

  return (
    <main className={`relative flex-1 overflow-hidden ${SAJU_BACKGROUND}`}>
      <PlumBranch className="absolute -top-2 -left-6 w-56 opacity-70 sm:w-72" />
      <Mountains className="absolute inset-x-0 bottom-0 h-40 w-full" />
      <Pavilion className="absolute bottom-14 left-[4%] hidden w-28 opacity-90 lg:block" />
      <div className="relative mx-auto grid w-full max-w-[68rem] items-center gap-10 px-4 py-10 sm:px-6 sm:py-14 lg:grid-cols-[1fr_28rem] lg:gap-14 lg:px-8">
        <div className="flex flex-col items-center text-center lg:items-start lg:text-left">
          <p className={`${SERIF} text-sm tracking-[0.4em] ${GOLD_TEXT}`}>萬壽道令 · 四柱房</p>
          <h1 className={`${SERIF} mt-3 text-4xl font-bold sm:text-5xl ${IVORY_TEXT}`}>만수도령의 사주방</h1>
          <p className={`mt-3 max-w-md text-base break-keep ${LAVENDER_TEXT}`}>
            태어난 날의 하늘과 땅의 기운, 여덟 글자로 그대의 사주를 펼쳐 드리지.
          </p>

          <div className="relative mt-6 w-full max-w-[18rem] sm:max-w-[24rem]">
            <span
              aria-hidden="true"
              className="absolute inset-x-[6%] top-[8%] bottom-[16%] rounded-full bg-[radial-gradient(closest-side,rgba(227,194,114,0.4),rgba(201,182,239,0.22)_55%,transparent)] blur-2xl"
            />
            <Image
              src="/images/mansu-doryeong.webp"
              alt="갓을 쓰고 보라색 한복을 입은 하얀 강아지 만수도령이 책상에 사주책을 펼쳐 놓은 모습"
              width={1312}
              height={1199}
              priority
              sizes="(min-width: 640px) 384px, 288px"
              className="relative h-auto w-full drop-shadow-[0_14px_30px_rgba(0,0,0,0.55)]"
            />
          </div>

          <div className="relative mt-2 w-full max-w-sm rounded-2xl border border-[#d9b45a]/50 bg-[#fbf5e8] px-5 py-3 text-center shadow-[0_10px_30px_-12px_rgba(0,0,0,0.7)]">
            <span
              aria-hidden="true"
              className="absolute -top-[7px] left-1/2 size-3 -translate-x-1/2 rotate-45 border-t border-l border-[#d9b45a]/50 bg-[#fbf5e8]"
            />
            <p className={`${SERIF} text-sm font-medium break-keep text-[#3b2c5a] sm:text-base`}>어서 오시개! 그대의 운명을 살펴봐 주겠네.</p>
          </div>
        </div>

        <SajuFrame className="p-6 sm:p-8">
          <p className={`${SERIF} text-xs tracking-[0.35em] ${GOLD_TEXT}`}>生年月日時</p>
          <h2 className={`${SERIF} mt-1 text-2xl font-semibold ${IVORY_TEXT}`}>태어난 날을 알려 주게</h2>
          <CloudDivider className="my-5" />
          <form onSubmit={handleSubmit} onChange={() => setMessage("")} className="grid gap-5">
            <div className={fieldClass}>
              <Label htmlFor="saju-name" className={labelClass}>
                이름
              </Label>
              <Input id="saju-name" name="name" autoComplete="name" className={inputClass} required />
            </div>

            <div className={fieldClass}>
              <Label htmlFor="saju-calendar" className={labelClass}>
                양력/음력
              </Label>
              <div className="flex items-center gap-3">
                <select
                  id="saju-calendar"
                  name="calendar"
                  value={calendar}
                  onChange={(event) => setCalendar(event.target.value === "lunar" ? "lunar" : "solar")}
                  className={`${selectClass} flex-1`}
                >
                  <option value="solar">양력</option>
                  <option value="lunar">음력</option>
                </select>
                {calendar === "lunar" && (
                  <Label htmlFor="saju-leap-month" className={checkLabelClass}>
                    <input id="saju-leap-month" name="isLeapMonth" type="checkbox" className="size-4 accent-[#d9b45a]" />
                    윤달
                  </Label>
                )}
              </div>
            </div>

            <div className={fieldClass}>
              <Label id="saju-birth-date-label" htmlFor="saju-birth-date" className={labelClass}>
                생년월일
              </Label>
              <BirthDateInput
                id="saju-birth-date"
                name="birthDate"
                labelId="saju-birth-date-label"
                className={birthDateGroupClass}
                calendar={calendar}
              />
            </div>

            <div className={fieldClass}>
              <Label htmlFor="saju-birth-time" className={labelClass}>
                태어난 시간
              </Label>
              <div className="flex items-center gap-3">
                <Input
                  id="saju-birth-time"
                  name="birthTime"
                  type="time"
                  disabled={birthTimeUnknown}
                  required={!birthTimeUnknown}
                  className={`${inputClass} flex-1 [color-scheme:dark]`}
                />
                <Label htmlFor="saju-birth-time-unknown" className={checkLabelClass}>
                  <input
                    id="saju-birth-time-unknown"
                    name="birthTimeUnknown"
                    type="checkbox"
                    checked={birthTimeUnknown}
                    onChange={(event) => setBirthTimeUnknown(event.target.checked)}
                    className="size-4 accent-[#d9b45a]"
                  />
                  모름
                </Label>
              </div>
              {birthTimeUnknown && (
                <p className={`text-xs break-keep ${GOLD_TEXT}`}>
                  태어난 시간을 모르면 시주(時柱)를 임의로 만들지 않고, 나머지 여섯 글자로 살펴봐요.
                </p>
              )}
            </div>

            <div className={fieldClass}>
              <Label htmlFor="saju-gender" className={labelClass}>
                성별
              </Label>
              <select id="saju-gender" name="gender" className={selectClass} defaultValue="" required>
                <option value="" disabled>
                  선택
                </option>
                <option value="female">여성</option>
                <option value="male">남성</option>
              </select>
              <p className={`text-xs ${MUTED_TEXT}`}>대운이 흐르는 방향(순행·역행)을 정할 때 써요.</p>
            </div>

            <Button
              type="submit"
              disabled={loading}
              className="mt-1 h-12 border border-[#e3c272]/70 bg-linear-to-r from-[#d9b45a] via-[#ecd08a] to-[#d9b45a] text-base font-semibold text-[#1b1538] shadow-[0_10px_26px_-10px_rgba(227,194,114,0.8)] hover:brightness-110"
            >
              <Sparkles className="size-4" aria-hidden="true" />
              {loading ? "사주를 펼치는 중…" : "만수도령에게 사주 보기"}
            </Button>
            {message && (
              <p role="alert" className="rounded-lg border border-amber-300/30 bg-amber-300/10 px-3 py-2 text-sm break-keep text-amber-100">
                {message}
              </p>
            )}
            <p className={`flex items-start gap-2 text-xs break-keep ${MUTED_TEXT}`}>
              <LockKeyhole className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
              입력한 정보는 계산에만 쓰이고 저장하지 않아요. 이름은 서버로 보내지 않아요.
            </p>
          </form>
        </SajuFrame>
      </div>
    </main>
  );
}
