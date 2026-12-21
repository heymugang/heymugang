"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Menu, Ship, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, api } from "@/lib/api";

const PROJECT_STEPS = [
  { number: "01", title: "데이터 탐색", id: "exploration" },
  { number: "02", title: "데이터 진단 및 전처리", id: "diagnosis" },
  { number: "03", title: "전처리 결과", id: "results" },
  { number: "04", title: "모델 학습", id: "model" },
  { number: "05", title: "생존 예측", id: "prediction" },
] as const;
type Step = (typeof PROJECT_STEPS)[number];

const CONTENTS = [
  { title: "데이터 준비", steps: PROJECT_STEPS.slice(0, 3) },
  { title: "모델 학습과 예측", steps: PROJECT_STEPS.slice(3) },
];

// GET /titanic/learning 응답 타입: backend/spokes/titanic/model/titanic_model.py 의 TitanicLearning 과 키가 같아야 합니다.
type StrategyAccuracy = {
  name: string;
  accuracy: number;
};

type TitanicLearning = {
  baseline_accuracy: number;
  scores: StrategyAccuracy[];
};

// POST /titanic/predict 요청·응답 타입: backend/spokes/titanic/model/titanic_model.py 의 같은 이름 모델과 키가 같아야 합니다.
type Gender = "male" | "female";
type Pclass = 1 | 2 | 3;

type TitanicPredictRequest = {
  gender: Gender;
  age: number;
  pclass: Pclass;
};

type TitanicPrediction = {
  survived: number;
  strategy: StrategyAccuracy;
};

const formatPercent = (ratio: number) => `${(ratio * 100).toFixed(1)}%`;

// GET /titanic 응답 타입: backend/spokes/titanic/model/titanic_model.py 의 TitanicStats 와 키가 같아야 합니다.
type TitanicStats = {
  train_count: number;
  test_count: number;
  survivor_count: number;
  survival_rate: number;
};

// 화면 라벨 ↔ 백엔드 키 매핑 (backend/spokes/titanic/service/titanic_service.py 의 summary 딕셔너리 키와 1:1)
const DATA_SUMMARY: { label: string; key: keyof TitanicStats; unit: string; digits?: number }[] = [
  { label: "학습 데이터", key: "train_count", unit: "명" },
  { label: "테스트 데이터", key: "test_count", unit: "명" },
  { label: "학습 데이터 생존자", key: "survivor_count", unit: "명" },
  { label: "학습 데이터 생존율", key: "survival_rate", unit: "%", digits: 1 },
];

type UsageFilter = "all" | "used" | "unused";

// 피처 엔지니어링 표 (backend/spokes/titanic/data/train.csv 891행 기준 요약)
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
  const [current, setCurrent] = useState<Step>(PROJECT_STEPS[0]);
  const [contentsOpen, setContentsOpen] = useState(false);
  // 교차검증은 백엔드 계산이 길어서 04 단계를 처음 열 때 요청하고, 이후에는 결과를 유지합니다.
  const [modelVisited, setModelVisited] = useState(false);
  const ContentsIcon = contentsOpen ? X : Menu;

  function selectStep(step: Step) {
    setCurrent(step);
    if (step.id === "model") setModelVisited(true);
  }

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

      <div className="mt-4 flex justify-end">
        <Button
          type="button"
          variant="outline"
          aria-expanded={contentsOpen}
          aria-controls="titanic-contents"
          onClick={() => setContentsOpen(!contentsOpen)}
        >
          <ContentsIcon aria-hidden="true" />
          {contentsOpen ? "목차 닫기" : "목차 보기"}
        </Button>
      </div>
      <nav
        id="titanic-contents"
        aria-label="타이타닉 목차"
        hidden={!contentsOpen}
        className="mt-3 rounded-xl border border-border bg-card p-3"
      >
        <div className="grid gap-4 sm:grid-cols-2">
          {CONTENTS.map(({ title, steps }) => (
            <div key={title}>
              <p className="mb-2 px-2 text-sm font-semibold">{title}</p>
              <ol>
                {steps.map((step) => (
                  <li key={step.id}>
                    <button
                      type="button"
                      aria-current={current.id === step.id ? "step" : undefined}
                      aria-controls={`titanic-step-${step.id}`}
                      onClick={() => selectStep(step)}
                      className="flex min-h-10 w-full cursor-pointer items-center gap-3 rounded-lg px-2 text-left text-sm text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring aria-[current=step]:bg-muted aria-[current=step]:font-semibold aria-[current=step]:text-foreground"
                    >
                      <span className="tabular-nums">{step.number}</span>
                      {step.title}
                    </button>
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </div>
      </nav>

      <h2 className="mt-5 mb-3 text-base font-bold">
        <span className="tabular-nums">{current.number}</span> {current.title}
      </h2>

      {/* 단계를 오가도 입력 상태가 유지되도록 콘텐츠는 hidden 으로만 전환합니다. */}
      <div id="titanic-step-exploration" hidden={current.id !== "exploration"}>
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
      </div>

      <div id="titanic-step-diagnosis" hidden={current.id !== "diagnosis"}>
        <FeatureEngineering />
      </div>

      <div id="titanic-step-results" hidden={current.id !== "results"}>
        <PendingStep />
      </div>

      <div id="titanic-step-model" hidden={current.id !== "model"}>
        {modelVisited && <ModelAccuracy />}
      </div>

      <div id="titanic-step-prediction" hidden={current.id !== "prediction"}>
        <SurvivalPrediction />
      </div>
    </section>
  );
}

function SurvivalPrediction() {
  const [gender, setGender] = useState<Gender>("female");
  const [age, setAge] = useState("25");
  const [pclass, setPclass] = useState<Pclass>(1);
  const [prediction, setPrediction] = useState<TitanicPrediction | null>(null);
  const [predicting, setPredicting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function predictSurvival(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const request: TitanicPredictRequest = { gender, age: Number(age), pclass };
    setPredicting(true);
    setError(null);
    setPrediction(null);
    try {
      setPrediction(await api<TitanicPrediction>("/titanic/predict", request));
    } catch (caught) {
      setError(caught instanceof ApiError && caught.status === 422 ? "입력값을 확인해 주세요." : "생존 예측에 실패했습니다.");
    } finally {
      setPredicting(false);
    }
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <form onSubmit={predictSurvival} className="grid content-start gap-3 rounded-xl border border-border bg-card p-4 text-sm">
        <div>
          <h3 className="font-semibold">나의 생존 가능성 예측</h3>
          <p className="mt-1 text-xs text-muted-foreground">내가 타이타닉에 탑승했다면?</p>
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="titanic-gender">성별</Label>
          <select
            id="titanic-gender"
            value={gender}
            onChange={(event) => {
              const value = event.target.value;
              if (value === "male" || value === "female") setGender(value);
            }}
            className={selectClass}
          >
            <option value="female">여성</option>
            <option value="male">남성</option>
          </select>
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="titanic-age">나이</Label>
          <Input
            id="titanic-age"
            type="number"
            inputMode="numeric"
            min={0}
            max={100}
            required
            value={age}
            onChange={(event) => setAge(event.target.value)}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="titanic-pclass">객실 등급</Label>
          <select
            id="titanic-pclass"
            value={pclass}
            onChange={(event) => {
              const value = Number(event.target.value);
              if (value === 1 || value === 2 || value === 3) setPclass(value);
            }}
            className={selectClass}
          >
            <option value={1}>1등석</option>
            <option value={2}>2등석</option>
            <option value={3}>3등석</option>
          </select>
        </div>
        <Button type="submit" disabled={predicting}>
          {predicting ? "예측하는 중…" : "생존 예측하기"}
        </Button>
      </form>

      <div className="grid content-start gap-3">
        <output
          aria-live="polite"
          className="grid min-h-32 place-content-center gap-1 rounded-xl border border-border bg-card p-4 text-center"
        >
          {error ? (
            <span role="alert" className="text-sm text-destructive">{error}</span>
          ) : prediction ? (
            <>
              <span className="text-sm text-muted-foreground">예측 결과</span>
              <strong className="text-2xl">{prediction.survived === 1 ? "생존" : "사망"}</strong>
              <span className="text-xs text-muted-foreground">
                {prediction.strategy.name} 모델 · 교차검증 정확도 {formatPercent(prediction.strategy.accuracy)}
              </span>
            </>
          ) : (
            <span className="text-sm text-muted-foreground">
              {predicting ? "7개 알고리즘을 비교해 최고 모델로 예측하는 중입니다…" : "정보를 입력하고 생존 예측하기를 눌러 주세요."}
            </span>
          )}
        </output>
        <p className="text-xs text-muted-foreground">
          교차검증 정확도가 가장 높은 알고리즘을 학습 데이터 전체로 학습해 예측합니다. 입력하지 않는 호칭·운임 구간·승선 항구는
          학습 데이터에서 같은 성별·나이대와 같은 객실 등급의 가장 흔한 값으로 채웁니다.
        </p>
      </div>
    </div>
  );
}

function PendingStep() {
  return (
    <p className="rounded-xl border border-dashed border-border p-6 text-center text-sm text-muted-foreground">
      이 단계는 백엔드 기능이 연결되면 표시됩니다.
    </p>
  );
}

function ModelAccuracy() {
  const [learning, setLearning] = useState<TitanicLearning | null>(null);
  const [learningError, setLearningError] = useState(false);

  useEffect(() => {
    let active = true;
    async function loadLearning() {
      try {
        const payload = await api<TitanicLearning>("/titanic/learning");
        if (active) setLearning(payload);
      } catch {
        if (active) setLearningError(true);
      }
    }

    void loadLearning();
    return () => {
      active = false;
    };
  }, []);

  if (learningError) {
    return <p role="alert" className="text-sm text-destructive">알고리즘별 정확도를 불러오지 못했습니다.</p>;
  }
  if (!learning) {
    return (
      <p role="status" className="rounded-xl border border-border bg-card p-6 text-center text-sm text-muted-foreground">
        7개 알고리즘을 교차검증하는 중입니다…
      </p>
    );
  }

  const baseline = learning.baseline_accuracy;

  return (
    <figure className="rounded-xl border border-border bg-card p-4">
      <figcaption>
        <h3 className="font-semibold">알고리즘별 정확도</h3>
        <p className="mt-1 text-xs text-muted-foreground">
          학습 데이터 층화 5-fold 교차검증 평균 정확도입니다. 모델 선택용 점수로, 새 데이터에 대한 성능 추정치가 아닙니다.
        </p>
      </figcaption>

      <ul aria-label="알고리즘별 교차검증 정확도" className="mt-4 space-y-2.5">
        {learning.scores.map(({ name, accuracy }) => (
          <li
            key={name}
            title={`${name} · 정확도 ${formatPercent(accuracy)} · 기준선 대비 +${((accuracy - baseline) * 100).toFixed(1)}%p`}
            className="grid grid-cols-[7.5rem_1fr_3.5rem] items-center gap-3 text-sm sm:grid-cols-[10rem_1fr_4rem]"
          >
            <span className="truncate">{name}</span>
            <div aria-hidden="true" className="relative h-3 rounded-r bg-muted">
              <div className="h-full rounded-r bg-foreground" style={{ width: `${accuracy * 100}%` }} />
              <div
                className="absolute -top-1 -bottom-1 border-l-2 border-dashed border-muted-foreground"
                style={{ left: `${baseline * 100}%` }}
              />
            </div>
            <span className="text-right font-medium tabular-nums">{formatPercent(accuracy)}</span>
          </li>
        ))}
      </ul>

      <div aria-hidden="true" className="mt-2 grid grid-cols-[7.5rem_1fr_3.5rem] gap-3 text-xs text-muted-foreground sm:grid-cols-[10rem_1fr_4rem]">
        <span />
        <div className="flex justify-between tabular-nums">
          <span>0%</span>
          <span>50%</span>
          <span>100%</span>
        </div>
        <span />
      </div>

      <p className="mt-3 flex items-center gap-2 text-xs text-muted-foreground">
        <span aria-hidden="true" className="inline-block h-3 border-l-2 border-dashed border-muted-foreground" />
        기준선 {formatPercent(baseline)}: 모든 승객을 사망으로 예측했을 때의 정확도
      </p>
    </figure>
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
