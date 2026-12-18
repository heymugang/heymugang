"use client";

import { useEffect, useState, type FormEvent } from "react";
import { CircleAlert, Play, RotateCcw } from "lucide-react";
import { allocationErrorMessage } from "@/components/cctv-allocation";
import { AlgorithmComparison, CheckPanel, PIXEL_PANEL } from "@/components/cctv-charts";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";
import {
  DEFAULT_ALLOCATION_REQUEST,
  PLAN_YEAR_RANGE,
  STRATEGIES,
  formatNumber,
  strategyLabel,
  type AllocationRequest,
  type AllocationSimulation,
  type StrategyName,
} from "@/lib/cctv-types";

type Outcome = { simulation: AllocationSimulation } | { error: string };
type FormValues = { year: string; total: string; min: string; max: string; strategy: StrategyName };

async function fetchSimulation(request: AllocationRequest): Promise<Outcome> {
  try {
    return { simulation: await api<AllocationSimulation>("/cctv/simulation", request) };
  } catch (caught) {
    return { error: allocationErrorMessage(caught) };
  }
}

const toForm = (request: AllocationRequest): FormValues => ({
  year: String(request.plan_year),
  total: String(request.total_units),
  min: String(request.min_units),
  max: String(request.max_units),
  strategy: request.strategy,
});

const toRequest = (form: FormValues): AllocationRequest => ({
  plan_year: Number(form.year),
  total_units: Number(form.total),
  min_units: Number(form.min),
  max_units: Number(form.max),
  strategy: form.strategy,
});

// 09 Folium 지도 시뮬레이션: 조건 입력 → POST /cctv/simulation(Builder·Handler·Strategy·Facade) → 결과·지도 갱신.
// initialRequest 로 처음 한 번 실행하고, 성공한 조건은 onApplied 로 08 최적화 알고리즘과 공유합니다.
// active: 09 단계가 보일 때만 iframe 을 만듭니다(숨겨진 iframe 에서 Leaflet 이 크기 0 으로 초기화되는 문제 방지).
export function CctvMap({
  initialRequest,
  active,
  onApplied,
}: {
  initialRequest: AllocationRequest;
  active: boolean;
  onApplied: (request: AllocationRequest) => void;
}) {
  const [initial] = useState(initialRequest);
  const [form, setForm] = useState<FormValues>(() => toForm(initial));
  const [simulation, setSimulation] = useState<AllocationSimulation | null>(null);
  const [pending, setPending] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void fetchSimulation(initial).then((outcome) => {
      if (!active) return;
      if ("simulation" in outcome) setSimulation(outcome.simulation);
      else setError(outcome.error);
      setPending(false);
    });
    return () => {
      active = false;
    };
  }, [initial]);

  async function run(request: AllocationRequest) {
    setPending(true);
    setError(null);
    const outcome = await fetchSimulation(request);
    if ("simulation" in outcome) {
      setSimulation(outcome.simulation);
      onApplied(request);
    } else {
      setError(outcome.error);
    }
    setPending(false);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void run(toRequest(form));
  }

  function reset() {
    setForm(toForm(DEFAULT_ALLOCATION_REQUEST));
    void run(DEFAULT_ALLOCATION_REQUEST);
  }

  const update = (key: keyof Omit<FormValues, "strategy">) => (value: string) => setForm((prev) => ({ ...prev, [key]: value }));
  const allocation = simulation?.allocation;
  const map = simulation?.map;
  const rows = allocation
    ? [...allocation.result.allocations].sort((a, b) => b.allocated_count - a.allocated_count || a.demand_rank - b.demand_rank)
    : [];
  const maxExisting = Math.max(...rows.map((item) => item.cctv_count), 1);

  return (
    <div className="grid gap-4">
      <form onSubmit={submit} aria-label="지도 시뮬레이션 설정" className={`grid gap-4 p-4 ${PIXEL_PANEL}`}>
        <div>
          <h3 className="font-semibold">시뮬레이션 설정</h3>
          <p className="mt-1 text-xs text-muted-foreground">
            배분 연도는 설치 계획 연도입니다. 치안 수요 점수는 CCTV 2026년 6월, 범죄·인구 2025년 실측 데이터로 계산하며 미래 예측값이 아닙니다.
          </p>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {([
            { id: "sim-year", label: "배분 연도", key: "year", unit: "년", min: PLAN_YEAR_RANGE.min, max: PLAN_YEAR_RANGE.max },
            { id: "sim-total", label: "신규 설치 목표", key: "total", unit: "대", min: 1, max: undefined },
            { id: "sim-min", label: "자치구별 최소", key: "min", unit: "대", min: 0, max: undefined },
            { id: "sim-max", label: "자치구별 최대", key: "max", unit: "대", min: 1, max: undefined },
          ] as const).map((field) => (
            <div key={field.id} className="grid gap-1.5">
              <Label htmlFor={field.id} className="text-xs">
                {field.label} <span className="text-muted-foreground">({field.unit})</span>
              </Label>
              <Input
                id={field.id}
                type="number"
                inputMode="numeric"
                step={1}
                min={field.min}
                max={field.max}
                required
                value={form[field.key]}
                onChange={(event) => update(field.key)(event.target.value)}
                className="rounded-none border-2"
              />
            </div>
          ))}
        </div>
        <fieldset>
          <legend className="mb-2 text-xs font-medium">배분 전략</legend>
          <div className="flex flex-wrap gap-2">
            {STRATEGIES.map((item) => (
              <label
                key={item.name}
                title={item.description}
                className="flex min-h-9 cursor-pointer items-center gap-2 border-2 border-border px-3 text-sm transition-colors hover:border-violet-400 has-checked:border-violet-400 has-checked:bg-violet-400/15 has-checked:font-semibold has-focus-visible:outline-2 has-focus-visible:outline-ring"
              >
                <input
                  type="radio"
                  name="sim-strategy"
                  value={item.name}
                  checked={form.strategy === item.name}
                  onChange={() => setForm((prev) => ({ ...prev, strategy: item.name }))}
                  className="size-4 accent-violet-500"
                />
                {item.label}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={pending} className="rounded-none">
            <Play aria-hidden="true" />
            {pending ? "조건 확인 및 계산 중…" : "조건 확인 및 시뮬레이션 실행"}
          </Button>
          <Button type="button" variant="outline" disabled={pending} onClick={reset} className="rounded-none border-2">
            <RotateCcw aria-hidden="true" />
            초기화
          </Button>
        </div>
      </form>

      <div aria-live="polite" className="grid gap-4">
        {error && (
          <p role="alert" className="flex items-start gap-2 border-2 border-destructive/60 p-3 text-sm text-destructive">
            <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
            {error}
          </p>
        )}

        {allocation && (
          <dl aria-busy={pending} className={`grid grid-cols-2 gap-3 lg:grid-cols-4 ${pending ? "opacity-60" : ""}`}>
            {[
              { label: "배분 연도", value: `${allocation.plan_year}년 (계획)` },
              { label: "분석 대상 자치구", value: `${allocation.district_count}개` },
              { label: "신규 설치 목표", value: `${formatNumber(allocation.total_units)}대` },
              { label: "배분 전략", value: strategyLabel(allocation.result.strategy) },
            ].map(({ label, value }) => (
              <div key={label} className={`p-3 ${PIXEL_PANEL}`}>
                <dt className="text-xs text-muted-foreground">{label}</dt>
                <dd className="mt-1 text-lg font-bold tabular-nums">{value}</dd>
              </div>
            ))}
          </dl>
        )}

        <figure className={`relative overflow-hidden ${PIXEL_PANEL}`}>
          {map && active ? (
            <iframe
              // Folium 이 만든 독립 HTML 을 sandbox(스크립트만 허용, 사이트와 다른 출처)로 격리해 표시합니다.
              srcDoc={map.html}
              sandbox="allow-scripts"
              title={`${map.plan_year}년 ${strategyLabel(map.strategy)} 배분 결과 서울시 자치구 단계구분도`}
              className={`block h-[420px] w-full border-0 transition-opacity sm:h-[560px] ${pending ? "opacity-50" : ""}`}
            />
          ) : (
            <div className="grid h-[420px] place-content-center text-sm text-muted-foreground sm:h-[560px]">
              {!error && "지도를 그리는 중입니다…"}
            </div>
          )}
          {pending && map && (
            <p role="status" className="absolute top-3 left-1/2 -translate-x-1/2 border-2 border-foreground/70 bg-card px-3 py-1 text-xs">
              조건을 확인하고 지도를 다시 그리는 중…
            </p>
          )}
          {map && (
            <figcaption className="grid gap-1 border-t-2 border-foreground/80 p-3 text-xs text-muted-foreground sm:flex sm:flex-wrap sm:justify-between">
              <span>
                <span className="font-semibold text-foreground">{map.plan_year}년 · {strategyLabel(map.strategy)}</span> · 배분 총합{" "}
                {formatNumber(map.total_allocated)}대 · 자치구 {map.district_count}개 · 최대 {map.max_allocated}대 · 색이 진할수록 많이 배분
              </span>
              <span>자치구에 마우스를 올리거나 누르면 상세 정보가 보입니다.</span>
              <span className="sm:basis-full">
                경계: {map.boundary_source} · 배경: 단색(보안 격리된 지도에서는 OpenStreetMap 타일 정책에 따라 외부 배경 타일을 요청하지 않습니다)
              </span>
            </figcaption>
          )}
        </figure>

        {allocation && (
          <div aria-busy={pending} className={`grid gap-4 ${pending ? "opacity-60" : ""}`}>
            <CheckPanel title="조건 확인 및 배분 검증 (Handler)" checks={[...allocation.condition_checks, ...allocation.result.checks]} />
            <div className="grid gap-4 xl:grid-cols-[3fr_2fr]">
              <div className={`overflow-x-auto ${PIXEL_PANEL}`}>
                <table className="w-full min-w-[560px] text-left text-sm">
                  <caption className="px-3 pt-3 text-left text-sm font-semibold">
                    자치구별 기존 CCTV · 추가 배분 비교
                    <span className="ml-2 text-xs font-normal text-muted-foreground">막대 길이는 열마다 따로 맞춘 비율입니다</span>
                  </caption>
                  <thead className="text-xs text-muted-foreground">
                    <tr className="border-b border-border">
                      <th scope="col" className="px-3 py-2 font-medium">자치구</th>
                      <th scope="col" className="px-3 py-2 font-medium">기존 CCTV (2026.6)</th>
                      <th scope="col" className="px-3 py-2 font-medium text-foreground">추가 배분 ({allocation.plan_year}년 계획)</th>
                      <th scope="col" className="px-3 py-2 text-right font-medium">배분 후</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((item) => (
                      <tr key={item.district} className="border-b border-border last:border-0">
                        <th scope="row" className="px-3 py-1.5 font-medium">{item.district}</th>
                        <td className="px-3 py-1.5">
                          <div className="flex items-center gap-2">
                            <div aria-hidden="true" className="h-2.5 w-24 bg-muted sm:w-32">
                              <div className="h-full bg-sky-400" style={{ width: `${(item.cctv_count / maxExisting) * 100}%` }} />
                            </div>
                            <span className="tabular-nums">{formatNumber(item.cctv_count)}</span>
                          </div>
                        </td>
                        <td className="px-3 py-1.5">
                          <div className="flex items-center gap-2">
                            <div aria-hidden="true" className="h-2.5 w-24 bg-muted sm:w-32">
                              <div
                                className={item.allocated_count === allocation.max_units ? "h-full bg-pink-400" : "h-full bg-violet-400"}
                                style={{ width: `${allocation.max_units > 0 ? (item.allocated_count / allocation.max_units) * 100 : 0}%` }}
                              />
                            </div>
                            <span className="font-semibold tabular-nums">+{item.allocated_count}</span>
                          </div>
                        </td>
                        <td className="px-3 py-1.5 text-right tabular-nums">{formatNumber(item.cctv_count_after)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <AlgorithmComparison comparisons={allocation.comparisons} selected={allocation.result.strategy} />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
