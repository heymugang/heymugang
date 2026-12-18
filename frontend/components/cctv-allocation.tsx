"use client";

import { useEffect, useState, type FormEvent } from "react";
import { CircleAlert } from "lucide-react";
import { AlgorithmComparison, BarList, ChartFigure, CheckPanel, PIXEL_PANEL } from "@/components/cctv-charts";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, api } from "@/lib/api";
import {
  STRATEGIES,
  formatNumber,
  strategyLabel,
  type AllocationRequest,
  type AllocationResult,
  type StrategyName,
} from "@/lib/cctv-types";

type Outcome = { result: AllocationResult } | { error: string };

// 400: ConditionHandler 가 돌려준 조건 위반 안내(백엔드 문구 그대로), 422: 자료형·범위 오류
export function allocationErrorMessage(caught: unknown): string {
  if (caught instanceof ApiError && caught.status === 422) return "입력값의 형식이나 허용 범위를 확인해 주세요.";
  return caught instanceof Error ? caught.message : "배분 결과를 불러오지 못했습니다.";
}

async function fetchAllocation(request: AllocationRequest): Promise<Outcome> {
  try {
    return { result: await api<AllocationResult>("/cctv", request) };
  } catch (caught) {
    return { error: allocationErrorMessage(caught) };
  }
}

// initialRequest: 처음 렌더링할 때 계산할 조건(지도에서 알고리즘을 바꾸면 이 값으로 다시 마운트됩니다).
// onApplied: 배분에 성공한 조건을 부모에 알려 지도와 같은 조건을 쓰게 합니다.
export function CctvAllocation({
  initialRequest,
  onApplied,
}: {
  initialRequest: AllocationRequest;
  onApplied: (request: AllocationRequest) => void;
}) {
  const [initial] = useState(initialRequest);
  const [strategy, setStrategy] = useState<StrategyName>(initial.strategy);
  const [totalUnits, setTotalUnits] = useState(String(initial.total_units));
  const [minUnits, setMinUnits] = useState(String(initial.min_units));
  const [maxUnits, setMaxUnits] = useState(String(initial.max_units));
  const [result, setResult] = useState<AllocationResult | null>(null);
  const [pending, setPending] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 이 영역이 처음 렌더링될 때 초기 조건으로 한 번 계산합니다.
  useEffect(() => {
    let active = true;
    void fetchAllocation(initial).then((outcome) => {
      if (!active) return;
      if ("result" in outcome) setResult(outcome.result);
      else setError(outcome.error);
      setPending(false);
    });
    return () => {
      active = false;
    };
  }, [initial]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError(null);
    const request: AllocationRequest = {
      plan_year: initial.plan_year, // 계획 연도는 09 지도 시뮬레이션에서 정한 값을 그대로 씁니다.
      strategy,
      total_units: Number(totalUnits),
      min_units: Number(minUnits),
      max_units: Number(maxUnits),
    };
    const outcome = await fetchAllocation(request);
    if ("result" in outcome) {
      setResult(outcome.result);
      onApplied(request);
    } else {
      setError(outcome.error);
    }
    setPending(false);
  }

  const selected = result?.result;
  const allocations = selected ? [...selected.allocations].sort((a, b) => b.allocated_count - a.allocated_count || a.demand_rank - b.demand_rank) : [];

  return (
    <div className="grid gap-4">
      <form onSubmit={submit} className={`grid gap-4 p-4 ${PIXEL_PANEL}`}>
        <fieldset className="grid gap-2">
          <legend className="mb-2 font-semibold">배분 알고리즘</legend>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
            {STRATEGIES.map((item) => (
              <label
                key={item.name}
                className="flex cursor-pointer flex-col gap-1 border-2 border-border p-3 text-sm transition-colors hover:border-violet-400 has-checked:border-violet-400 has-checked:bg-violet-400/15 has-focus-visible:outline-2 has-focus-visible:outline-ring"
              >
                <span className="flex items-center gap-2 font-semibold">
                  <input
                    type="radio"
                    name="cctv-strategy"
                    value={item.name}
                    checked={strategy === item.name}
                    onChange={() => setStrategy(item.name)}
                    className="size-4 accent-violet-500"
                  />
                  {item.label}
                </span>
                <span className="text-xs text-muted-foreground">{item.description}</span>
              </label>
            ))}
          </div>
        </fieldset>

        <div className="grid grid-cols-3 gap-3 sm:max-w-lg">
          {([
            { id: "cctv-total", label: "총 대수", value: totalUnits, set: setTotalUnits },
            { id: "cctv-min", label: "구별 최소", value: minUnits, set: setMinUnits },
            { id: "cctv-max", label: "구별 최대", value: maxUnits, set: setMaxUnits },
          ] as const).map(({ id, label, value, set }) => (
            <div key={id} className="grid gap-1.5">
              <Label htmlFor={id} className="text-xs">{label}</Label>
              <Input
                id={id}
                type="number"
                inputMode="numeric"
                min={0}
                step={1}
                required
                value={value}
                onChange={(event) => set(event.target.value)}
                className="rounded-none border-2"
              />
            </div>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={pending} className="rounded-none">
            {pending ? "배분 계산 중…" : "배분 실행"}
          </Button>
          <p className="text-xs text-muted-foreground">
            가중치는 범죄율 40% · CCTV 부족도 30% · 인구 20% · 검거율 보완 10% (설계안 기본값)입니다.
          </p>
        </div>
      </form>

      <div aria-live="polite" className="grid gap-4">
        {error && (
          <p role="alert" className="flex items-start gap-2 border-2 border-destructive/60 p-3 text-sm text-destructive">
            <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
            {error}
          </p>
        )}
        {pending && !result && (
          <p role="status" className={`p-6 text-center text-sm text-muted-foreground ${PIXEL_PANEL}`}>
            5가지 알고리즘으로 배분을 계산하는 중입니다…
          </p>
        )}

        {result && selected && (
          <div aria-busy={pending} className={`grid gap-4 ${pending ? "opacity-60" : ""}`}>
            <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              {[
                { label: "알고리즘", value: strategyLabel(selected.strategy) },
                { label: "목적함수 (Σ 점수 × 대수)", value: selected.objective_value.toFixed(2) },
                { label: "배분 총합", value: `${formatNumber(selected.total_allocated)}대` },
                { label: "구별 최소 ~ 최대", value: `${selected.min_allocated} ~ ${selected.max_allocated}대` },
              ].map(({ label, value }) => (
                <div key={label} className={`p-3 ${PIXEL_PANEL}`}>
                  <dt className="text-xs text-muted-foreground">{label}</dt>
                  <dd className="mt-1 text-lg font-bold tabular-nums">{value}</dd>
                </div>
              ))}
            </dl>

            <CheckPanel title="검증 결과 (Chain of Responsibility)" checks={[...result.condition_checks, ...selected.checks]} />

            <div className="grid gap-4 lg:grid-cols-2">
              <ChartFigure
                title={`자치구별 추가 배분 대수 · ${strategyLabel(selected.strategy)}`}
                description={`분홍색: 구별 최대 ${result.max_units}대를 받은 구`}
              >
                <BarList
                  label="자치구별 추가 배분 대수"
                  max={result.max_units}
                  items={allocations.map((item) => ({
                    label: item.district,
                    value: item.allocated_count,
                    display: `${item.allocated_count}대`,
                    highlight: item.allocated_count === result.max_units,
                    title: `${item.district} · 수요 ${item.demand_rank}위 · ${item.allocated_count}대 배분 (현재 ${formatNumber(item.cctv_count)} → ${formatNumber(item.cctv_count_after)})`,
                  }))}
                />
              </ChartFigure>

              <AlgorithmComparison comparisons={result.comparisons} selected={selected.strategy} />
            </div>

            <div className={`overflow-x-auto ${PIXEL_PANEL}`}>
              <table className="w-full min-w-[640px] text-left text-sm">
                <caption className="px-3 pt-3 text-left text-sm font-semibold">배분 결과표 · 수요 점수 순위순</caption>
                <thead className="text-xs text-muted-foreground">
                  <tr className="border-b border-border">
                    <th scope="col" className="px-3 py-2 font-medium">수요 순위</th>
                    <th scope="col" className="px-3 py-2 font-medium">자치구</th>
                    <th scope="col" className="px-3 py-2 text-right font-medium">수요 점수</th>
                    <th scope="col" className="px-3 py-2 text-right font-medium">현재 CCTV</th>
                    <th scope="col" className="px-3 py-2 text-right font-medium text-foreground">추가 배분</th>
                    <th scope="col" className="px-3 py-2 text-right font-medium">배분 후</th>
                  </tr>
                </thead>
                <tbody>
                  {[...selected.allocations].sort((a, b) => a.demand_rank - b.demand_rank).map((item) => (
                    <tr key={item.district} className="border-b border-border last:border-0">
                      <td className="px-3 py-2 tabular-nums">{item.demand_rank}</td>
                      <th scope="row" className="px-3 py-2 font-medium">{item.district}</th>
                      <td className="px-3 py-2 text-right tabular-nums">{item.demand_score.toFixed(3)}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{formatNumber(item.cctv_count)}</td>
                      <td className="px-3 py-2 text-right font-semibold tabular-nums">+{item.allocated_count}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{formatNumber(item.cctv_count_after)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <section aria-labelledby="cctv-allocation-limits" className={`p-4 text-sm ${PIXEL_PANEL}`}>
              <h3 id="cctv-allocation-limits" className="font-semibold">배분 결과 해석 시 유의점</h3>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-muted-foreground">
                {result.limitations.slice(0, 3).map((text) => (
                  <li key={text}>{text}</li>
                ))}
              </ul>
            </section>
          </div>
        )}
      </div>
    </div>
  );
}
