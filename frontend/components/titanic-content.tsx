"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Ship } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";

const stages = ["데이터 탐색", "전처리", "모델 학습", "생존 예측"];

// GET /titanic 응답 타입: backend/titanic/model/titanic_model.py 의 TitanicStats 와 키가 같아야 합니다.
type TitanicStats = {
  train_count: number;
  test_count: number;
  survivor_count: number;
  survival_rate: number;
};

// 화면 라벨 ↔ 백엔드 키 매핑 (backend/titanic/service/titanic_service.py 의 summary 딕셔너리 키와 1:1)
const DATA_SUMMARY: { label: string; key: keyof TitanicStats; unit: string; digits?: number }[] = [
  { label: "학습 데이터", key: "train_count", unit: "명" },
  { label: "테스트 데이터", key: "test_count", unit: "명" },
  { label: "학습 데이터 생존자", key: "survivor_count", unit: "명" },
  { label: "학습 데이터 생존율", key: "survival_rate", unit: "%", digits: 1 },
];

const models = [
  { name: "Logistic Regression", accuracy: 79 },
  { name: "Decision Tree", accuracy: 77 },
  { name: "Random Forest", accuracy: 82 },
  { name: "KNN", accuracy: 75 },
];

const selectClass = "h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm text-foreground";

export function TitanicContent() {
  const [survived, setSurvived] = useState<boolean | null>(null);
  const [stats, setStats] = useState<TitanicStats | null>(null);
  const [statsError, setStatsError] = useState(false);

  useEffect(() => {
    let active = true;
    async function loadStats() {
      try {
        const payload = await api<TitanicStats>("/titanic");
        if (active) setStats(payload);
      } catch {
        if (active) setStatsError(true);
      }
    }

    void loadStats();
    return () => {
      active = false;
    };
  }, []);

  function predict(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const age = Number(data.get("age"));
    const passengerClass = data.get("passengerClass");
    const isFemale = data.get("gender") === "female";
    setSurvived((isFemale && passengerClass !== "3") || (age < 16 && passengerClass !== "3"));
  }

  return (
    <section aria-labelledby="titanic-project-title" className="mx-auto mt-6 max-w-6xl rounded-2xl border border-border bg-background p-3 text-foreground sm:p-5">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-4">
        <div className="flex items-center gap-2.5">
          <Ship aria-hidden="true" className="size-5 shrink-0" />
          <div>
            <h1 id="titanic-project-title" className="text-lg font-bold">타이타닉 생존자 예측</h1>
            <p className="text-xs text-muted-foreground">Titanic · Machine Learning Project</p>
          </div>
        </div>
        <span className="rounded-full bg-muted px-2 py-1 text-xs text-secondary-foreground">실습 프로젝트 01</span>
      </header>

      <ol className="my-4 grid grid-cols-2 gap-2 text-xs text-muted-foreground sm:grid-cols-4 sm:text-sm">
        {stages.map((stage, index) => (
          <li key={stage}>{index + 1}. {stage}</li>
        ))}
      </ol>

      {statsError && <p role="alert" className="mb-2 text-sm text-destructive">데이터 요약을 불러오지 못했습니다.</p>}
      {!stats && !statsError && <p role="status" className="sr-only">데이터 요약을 불러오는 중입니다.</p>}
      <dl aria-busy={!stats && !statsError} className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {DATA_SUMMARY.map(({ label, key, unit, digits }) => (
          <div key={key} className="rounded-xl border border-border bg-card p-3">
            <dt className="text-xs text-muted-foreground sm:text-sm">{label}</dt>
            <dd className="mt-1 text-lg font-bold tabular-nums">
              {stats ? `${digits === undefined ? stats[key] : stats[key].toFixed(digits)}${unit}` : "—"}
            </dd>
          </div>
        ))}
      </dl>

      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <Card className="gap-3 border border-border bg-card p-3 text-foreground ring-0 sm:p-4">
          <div>
            <h2 className="font-semibold">알고리즘 성능 비교</h2>
            <p className="mt-1 text-xs text-muted-foreground">정확도 · 예시 데이터</p>
          </div>
          <ul className="space-y-3">
            {models.map(({ name, accuracy }) => (
              <li key={name}>
                <div className="mb-1 flex justify-between gap-2 text-xs text-secondary-foreground">
                  <span>{name}</span>
                  <span className="tabular-nums">{accuracy}%</span>
                </div>
                <div aria-hidden="true" className="h-1.5 rounded-full bg-muted">
                  <div className="h-full rounded-full bg-slate-500" style={{ width: `${accuracy}%` }} />
                </div>
              </li>
            ))}
          </ul>
        </Card>

        <Card className="gap-3 border border-border bg-card p-3 text-foreground ring-0 sm:p-4">
          <div>
            <h2 className="font-semibold">나의 생존 가능성 예측</h2>
            <p className="mt-1 text-xs text-muted-foreground">내가 타이타닉에 탑승했다면?</p>
          </div>
          <form onSubmit={predict} className="grid gap-2">
            <div className="grid gap-1.5">
              <Label htmlFor="titanic-gender">성별</Label>
              <select id="titanic-gender" name="gender" defaultValue="female" className={selectClass}>
                <option value="female">여성</option>
                <option value="male">남성</option>
              </select>
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="titanic-age">나이</Label>
              <Input id="titanic-age" name="age" type="number" min={0} max={120} defaultValue={25} required className="border-input bg-background text-foreground" />
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="titanic-class">객실 등급</Label>
              <select id="titanic-class" name="passengerClass" defaultValue="1" className={selectClass}>
                <option value="1">1등석</option>
                <option value="2">2등석</option>
                <option value="3">3등석</option>
              </select>
            </div>
            <Button type="submit" className="mt-1">생존 예측하기</Button>
          </form>

          <div aria-live="polite" className="rounded-lg border border-border p-2 text-center">
            <p className="text-xs text-muted-foreground">예측 결과 예시</p>
            <p className={`mt-1 text-lg font-bold ${survived === false ? "text-destructive" : "text-emerald-700 dark:text-emerald-400"}`}>
              {survived === false ? "미생존" : "생존"}
            </p>
          </div>
        </Card>
      </div>
    </section>
  );
}
