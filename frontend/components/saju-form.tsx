"use client";

import { useState, type FormEvent } from "react";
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

const selectClass = "h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm text-foreground";
const fieldClass = "grid min-w-0 gap-y-2";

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
    <main className="flex-1 px-4 py-6 sm:px-6">
      <Card className="mx-auto w-full max-w-xl p-5 sm:p-6">
        <h1 className="text-xl font-semibold">사주풀이</h1>
        <form onSubmit={handleSubmit} onChange={resetResult} className="grid gap-5">
          <div className={fieldClass}>
            <Label htmlFor="saju-name">이름</Label>
            <Input id="saju-name" name="name" autoComplete="name" className="h-9" required />
          </div>
          <div className="grid grid-cols-2 items-start gap-x-4 gap-y-5">
            <div className={fieldClass}>
              <Label htmlFor="saju-birth-date">생년월일</Label>
              <Input id="saju-birth-date" name="birthDate" type="date" className="h-9" required />
            </div>
            <div className={fieldClass}>
              <Label htmlFor="saju-birth-time">태어난 시간</Label>
              <div className="flex items-center gap-3">
                <Input
                  id="saju-birth-time"
                  name="birthTime"
                  type="time"
                  disabled={birthTimeUnknown}
                  required={!birthTimeUnknown}
                  className="h-9 flex-1"
                />
                <Label htmlFor="saju-birth-time-unknown" className="shrink-0 whitespace-nowrap">
                  <input
                    id="saju-birth-time-unknown"
                    name="birthTimeUnknown"
                    type="checkbox"
                    checked={birthTimeUnknown}
                    onChange={(event) => setBirthTimeUnknown(event.target.checked)}
                    className="size-4 accent-primary"
                  />
                  모름
                </Label>
              </div>
            </div>
            <div className={fieldClass}>
              <Label htmlFor="saju-calendar">양력/음력</Label>
              <select id="saju-calendar" name="calendar" className={selectClass}>
                <option value="solar">양력</option>
                <option value="lunar">음력</option>
              </select>
            </div>
            <div className={fieldClass}>
              <Label htmlFor="saju-gender">성별</Label>
              <select id="saju-gender" name="gender" className={selectClass} defaultValue="" required>
                <option value="" disabled>선택</option>
                <option value="female">여성</option>
                <option value="male">남성</option>
              </select>
            </div>
          </div>
          <Button type="submit" disabled={loading}>
            {loading ? "조회 중…" : "사주풀이 결과 보기"}
          </Button>
          {message && (
            <p role="status" className="text-sm text-muted-foreground">
              {message}
            </p>
          )}
          {lunarInfo && (
            <section
              aria-label="음력 및 간지 정보"
              className="grid gap-3 rounded-xl border border-border p-4"
            >
              <div>
                <p className="text-xs text-muted-foreground">음력 생년월일</p>
                <p className="mt-0.5 text-base font-semibold">
                  {lunarInfo.lunar_year}년 {lunarInfo.lunar_month}월 {lunarInfo.lunar_day}일
                  <span className="ml-1.5 text-sm font-normal text-muted-foreground">
                    ({lunarInfo.is_leap_month ? "윤달" : "평달"} · 양력 {lunarInfo.solar_date}{" "}
                    {lunarInfo.weekday}요일)
                  </span>
                </p>
              </div>
              <dl className="grid grid-cols-3 gap-2 text-center">
                {[
                  { label: "연주 (세차)", value: lunarInfo.year_ganji },
                  { label: "월주 (월건)", value: lunarInfo.month_ganji || "윤달 (월건 없음)" },
                  { label: "일주 (일진)", value: lunarInfo.day_ganji },
                ].map((item) => (
                  <div key={item.label} className="rounded-lg bg-muted px-2 py-3">
                    <dt className="text-xs text-muted-foreground">{item.label}</dt>
                    <dd className="mt-1 text-sm font-semibold">{item.value}</dd>
                  </div>
                ))}
              </dl>
            </section>
          )}
        </form>
      </Card>
    </main>
  );
}
