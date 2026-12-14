"use client";

import { useEffect, useState } from "react";
import { Ship } from "lucide-react";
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

type UsageFilter = "all" | "used" | "unused";

// 피처 엔지니어링 표 (backend/titanic/data/train.csv 891행 기준 요약)
const FEATURES: {
  key: string;
  label: string;
  dataType: string;
  scale: string;
  missing: string;
  outlier: string;
  defaultUsed: boolean;
  methods: string[];
}[] = [
  { key: "PassengerId", label: "승객 번호", dataType: "정수 (int)", scale: "1 ~ 891 · 식별자", missing: "0", outlier: "없음", defaultUsed: false, methods: ["제거", "그대로 사용"] },
  { key: "Pclass", label: "객실 등급", dataType: "범주형 · 순서 (int)", scale: "1 · 2 · 3", missing: "0", outlier: "없음", defaultUsed: true, methods: ["그대로 사용", "원-핫 인코딩"] },
  { key: "Name", label: "이름", dataType: "문자열 (str)", scale: "—", missing: "0", outlier: "없음", defaultUsed: false, methods: ["호칭(Title) 추출", "제거"] },
  { key: "Sex", label: "성별", dataType: "범주형 (str)", scale: "male · female", missing: "0", outlier: "없음", defaultUsed: true, methods: ["레이블 인코딩", "원-핫 인코딩"] },
  { key: "Age", label: "나이", dataType: "실수 (float)", scale: "0.42 ~ 80", missing: "177 (19.9%)", outlier: "고령 소수", defaultUsed: true, methods: ["중앙값 대체", "호칭별 중앙값 대체", "구간화 (Binning)", "결측 행 제거"] },
  { key: "SibSp", label: "형제·배우자 수", dataType: "정수 (int)", scale: "0 ~ 8", missing: "0", outlier: "5 이상 소수", defaultUsed: true, methods: ["그대로 사용", "가족 수로 합치기", "구간화 (Binning)"] },
  { key: "Parch", label: "부모·자녀 수", dataType: "정수 (int)", scale: "0 ~ 6", missing: "0", outlier: "4 이상 소수", defaultUsed: true, methods: ["그대로 사용", "가족 수로 합치기", "구간화 (Binning)"] },
  { key: "Ticket", label: "티켓 번호", dataType: "문자열 (str)", scale: "—", missing: "0", outlier: "없음", defaultUsed: false, methods: ["제거", "접두어 추출"] },
  { key: "Fare", label: "운임", dataType: "실수 (float)", scale: "0 ~ 512.33", missing: "0", outlier: "상위 극단값 (512.33)", defaultUsed: true, methods: ["로그 변환", "표준화", "구간화 (Binning)", "그대로 사용"] },
  { key: "Cabin", label: "객실 번호", dataType: "문자열 (str)", scale: "—", missing: "687 (77.1%)", outlier: "없음", defaultUsed: false, methods: ["제거", "갑판 문자 추출", "결측 여부 플래그"] },
  { key: "Embarked", label: "승선 항구", dataType: "범주형 (str)", scale: "C · Q · S", missing: "2 (0.2%)", outlier: "없음", defaultUsed: true, methods: ["최빈값(S) 대체 + 원-핫", "최빈값(S) 대체 + 레이블", "결측 행 제거"] },
];

const selectClass = "h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm text-foreground";

export function TitanicContent() {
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

      <FeatureEngineering />
    </section>
  );
}

function FeatureEngineering() {
  const [used, setUsed] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(FEATURES.map(({ key, defaultUsed }) => [key, defaultUsed])),
  );
  const [methods, setMethods] = useState<Record<string, string>>(() =>
    Object.fromEntries(FEATURES.map(({ key, methods: options }) => [key, options[0]])),
  );
  const [filter, setFilter] = useState<UsageFilter>("all");

  const usedCount = FEATURES.filter(({ key }) => used[key]).length;
  const rows = FEATURES.filter(({ key }) =>
    filter === "all" ? true : filter === "used" ? used[key] : !used[key],
  );

  return (
    <div className="mt-6">
      <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-semibold">피처 엔지니어링</h2>
          <p className="mt-1 text-xs text-muted-foreground">
            학습에 사용할 피처를 고르고 처리 방법을 정해 보세요. 타깃: 생존 여부(Survived) · 선택된 피처 {usedCount}/
            {FEATURES.length}개
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Label htmlFor="feature-filter" className="whitespace-nowrap text-xs text-muted-foreground">
            보기
          </Label>
          <select
            id="feature-filter"
            value={filter}
            onChange={(event) => {
              const value = event.target.value;
              if (value === "all" || value === "used" || value === "unused") setFilter(value);
            }}
            className={`${selectClass} w-28`}
          >
            <option value="all">전체</option>
            <option value="used">사용</option>
            <option value="unused">미사용</option>
          </select>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-border">
        <table className="w-full min-w-[820px] text-left text-sm">
          <thead className="bg-muted/50 text-xs text-muted-foreground">
            <tr>
              <th scope="col" className="w-14 px-3 py-2.5 text-center font-medium">사용</th>
              <th scope="col" className="px-3 py-2.5 font-medium">피처</th>
              <th scope="col" className="px-3 py-2.5 font-medium">데이터 타입</th>
              <th scope="col" className="px-3 py-2.5 font-medium">스케일</th>
              <th scope="col" className="px-3 py-2.5 font-medium">결측치</th>
              <th scope="col" className="px-3 py-2.5 font-medium">아웃라이어</th>
              <th scope="col" className="w-60 px-3 py-2.5 font-medium">처리 방법</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ key, label, dataType, scale, missing, outlier, methods: options }) => (
              <tr key={key} className={`border-t border-border ${used[key] ? "" : "text-muted-foreground"}`}>
                <td className="px-3 py-2 text-center">
                  <input
                    type="checkbox"
                    aria-label={`${label}(${key}) 사용`}
                    checked={used[key]}
                    onChange={(event) => setUsed((prev) => ({ ...prev, [key]: event.target.checked }))}
                    className="size-4 accent-foreground"
                  />
                </td>
                <th scope="row" className="px-3 py-2 font-medium">
                  {label} <span className="text-muted-foreground">({key})</span>
                </th>
                <td className="px-3 py-2">{dataType}</td>
                <td className="px-3 py-2 tabular-nums">{scale}</td>
                <td className={`px-3 py-2 tabular-nums ${missing === "0" ? "" : "text-amber-600 dark:text-amber-400"}`}>
                  {missing}
                </td>
                <td className="px-3 py-2">{outlier}</td>
                <td className="px-3 py-2">
                  <select
                    aria-label={`${label}(${key}) 처리 방법`}
                    value={methods[key]}
                    disabled={!used[key]}
                    onChange={(event) => setMethods((prev) => ({ ...prev, [key]: event.target.value }))}
                    className={`${selectClass} disabled:opacity-50`}
                  >
                    {options.map((option) => (
                      <option key={option} value={option}>
                        {option}
                      </option>
                    ))}
                  </select>
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr className="border-t border-border">
                <td colSpan={7} className="px-3 py-6 text-center text-muted-foreground">
                  해당하는 피처가 없습니다.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
