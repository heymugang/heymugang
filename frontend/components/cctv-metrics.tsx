"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { BarList, ChartFigure, Heatmap, PIXEL_PANEL, ScatterPlot } from "@/components/cctv-charts";
import { Label } from "@/components/ui/label";
import {
  CRIME_TYPE_LABELS,
  METRIC_LABELS,
  WEIGHT_LABELS,
  formatDecimal,
  formatNumber,
  formatPercent,
  type CctvMetrics,
  type DemandWeights,
  type DistrictMetric,
} from "@/lib/cctv-types";

// 산점도 축으로 고를 수 있는 DistrictMetric 필드
const AXES = ["cctv_density", "crime_rate", "arrest_rate", "population", "cctv_count", "crime_count", "demand_score"] as const;
type Axis = (typeof AXES)[number];
const AXIS_UNITS: Record<Axis, string> = {
  cctv_density: "인구 1천 명당 대",
  crime_rate: "인구 10만 명당 건",
  arrest_rate: "검거/발생",
  population: "명",
  cctv_count: "대",
  crime_count: "건",
  demand_score: "0~1",
};
const SCORE_COLUMNS: { key: keyof DistrictMetric; weight: keyof DemandWeights }[] = [
  { key: "crime_rate_score", weight: "crime_rate" },
  { key: "cctv_shortage_score", weight: "cctv_shortage" },
  { key: "population_score", weight: "population" },
  { key: "arrest_need_score", weight: "arrest_need" },
];
const CRIME_TYPES = ["murder", "robbery", "sexual_assault", "theft", "violence"];
const TOP_COUNT = 5;

const selectClass = "h-9 rounded-none border-2 border-foreground/70 bg-background px-2 text-sm text-foreground";

function formatAxis(axis: Axis, value: number) {
  if (axis === "arrest_rate") return formatPercent(value, 0);
  if (axis === "demand_score") return value.toFixed(2);
  if (axis === "population" || axis === "cctv_count" || axis === "crime_count") return formatNumber(Math.round(value));
  return formatDecimal(value, 1);
}

export function CctvMetricsSection({ metrics, onApplied }: {
  metrics: CctvMetrics;
  onApplied: (result: CctvMetrics) => void;
}) {
  const [draft, setDraft] = useState<DemandWeights>(() => ({
    crime_rate: Math.round(metrics.weights.crime_rate * 100),
    cctv_shortage: Math.round(metrics.weights.cctv_shortage * 100),
    population: Math.round(metrics.weights.population * 100),
    arrest_need: Math.round(metrics.weights.arrest_need * 100),
  }));
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const total = Object.values(draft).reduce((sum, value) => sum + value, 0);

  async function submitWeights() {
    if (total !== 100 || pending) return;
    setPending(true);
    setError(null);
    try {
      const weights: DemandWeights = {
        crime_rate: draft.crime_rate / 100,
        cctv_shortage: draft.cctv_shortage / 100,
        population: draft.population / 100,
        arrest_need: draft.arrest_need / 100,
      };
      const result = await api<CctvMetrics>("/cctv/metrics", weights);
      onApplied(result);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "요청 실패");
    } finally {
      setPending(false);
    }
  }

  const [xAxis, setXAxis] = useState<Axis>("cctv_density");
  const [yAxis, setYAxis] = useState<Axis>("crime_rate");
  const [heatMode, setHeatMode] = useState<"arrest_rate" | "occurrence_count">("arrest_rate");

  const ranked = metrics.districts; // 백엔드가 rank 오름차순으로 내려줍니다.
  const topDistricts = new Set(ranked.filter((item) => item.rank <= TOP_COUNT).map((item) => item.district));
  const points = ranked.flatMap((item) => {
    const x = item[xAxis];
    const y = item[yAxis];
    return x === null || y === null ? [] : [{ label: item.district, x, y, highlight: topDistricts.has(item.district) }];
  });

  const cellMap = new Map(metrics.crime_types.map((cell) => [`${cell.district}|${cell.crime_type}`, cell]));
  const occurrenceMax = new Map(
    CRIME_TYPES.map((type) => [
      type,
      Math.max(...metrics.crime_types.filter((cell) => cell.crime_type === type).map((cell) => cell.occurrence_count), 0),
    ]),
  );
  const correlationMap = new Map(metrics.correlations.map((cell) => [`${cell.metric_x}|${cell.metric_y}`, cell.coefficient]));
  const correlationKeys = [...new Set(metrics.correlations.map((cell) => cell.metric_x))];
  const exceededCount = metrics.crime_types.filter((cell) => cell.exceeds_occurrence).length;

  return (
    <div className="grid gap-4">
      <section aria-labelledby="cctv-weights" className={`p-4 ${PIXEL_PANEL}`}>
        <h3 id="cctv-weights" className="font-semibold">치안 수요 점수 가중치</h3>
        <p className="mt-1 text-xs text-muted-foreground">
          각 지표를 Min-Max(0~1)로 정규화하고, CCTV 밀도와 검거율은 1에서 빼 역방향 점수로 바꾼 뒤 가중합합니다.
        </p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          {(Object.keys(WEIGHT_LABELS) as (keyof DemandWeights)[]).map((key) => (
            <div key={key} className="border-2 border-violet-400/70 bg-violet-400/10 p-3">
              <div className="flex items-center justify-between gap-2">
                <Label htmlFor={`weight-${key}`}>{WEIGHT_LABELS[key]}</Label>
                <span className="font-bold tabular-nums">{draft[key]}%</span>
              </div>
              <input
                id={`weight-${key}`}
                type="range"
                min={0}
                max={100}
                step={1}
                disabled={pending}
                value={draft[key]}
                onChange={(event) => setDraft((prev) => ({
                  ...prev,
                  [key]: Number(event.target.value),
                }))}
                className="mt-3 w-full cursor-pointer accent-violet-500"
              />
              <p className="text-xs text-muted-foreground">
                현재 적용: {formatPercent(metrics.weights[key], 0)}
              </p>
            </div>
          ))}
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <p aria-live="polite" className={total === 100 ? "font-bold text-emerald-500" : "font-bold text-destructive"}>
            합계: {total}% / 100%
          </p>
          <Button
            type="button"
            disabled={pending || total !== 100}
            onClick={submitWeights}
            className="rounded-none"
          >
            {pending ? "계산 중..." : "전송 및 수요 점수 재계산"}
          </Button>
          <Button
            type="button"
            variant="outline"
            disabled={pending}
            className="rounded-none"
            onClick={() => {
              setDraft({ crime_rate: 40, cctv_shortage: 30, population: 20, arrest_need: 10 });
              setError(null);
            }}
          >
            입력 초기화
          </Button>
        </div>
        {error && <p role="alert" className="mt-2 text-sm text-destructive">{error}</p>}
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
        <ChartFigure title="자치구별 치안 수요 점수" description={`분홍색: 수요 점수 상위 ${TOP_COUNT}개 구`}>
          <BarList
            label="자치구별 치안 수요 점수"
            max={1}
            items={ranked.map((item) => ({
              label: item.district,
              value: item.demand_score,
              display: item.demand_score.toFixed(3),
              highlight: topDistricts.has(item.district),
              title: `${item.rank}위 ${item.district} · 수요 점수 ${item.demand_score.toFixed(3)}`,
            }))}
          />
        </ChartFigure>

        <ChartFigure
          title="지표 산점도"
          description="점에 마우스를 올리면 값이 보입니다. 이름이 표시된 점은 수요 점수 상위 구입니다."
        >
          <div className="mb-3 flex flex-wrap gap-3">
            {([
              { id: "cctv-x-axis", label: "가로축", value: xAxis, set: setXAxis },
              { id: "cctv-y-axis", label: "세로축", value: yAxis, set: setYAxis },
            ] as const).map(({ id, label, value, set }) => (
              <div key={id} className="flex items-center gap-2">
                <Label htmlFor={id} className="text-xs text-muted-foreground">{label}</Label>
                <select
                  id={id}
                  value={value}
                  onChange={(event) => {
                    const next = AXES.find((axis) => axis === event.target.value);
                    if (next) set(next);
                  }}
                  className={selectClass}
                >
                  {AXES.map((axis) => (
                    <option key={axis} value={axis}>{METRIC_LABELS[axis]}</option>
                  ))}
                </select>
              </div>
            ))}
          </div>
          <ScatterPlot
            points={points}
            xLabel={`${METRIC_LABELS[xAxis]} (${AXIS_UNITS[xAxis]})`}
            yLabel={`${METRIC_LABELS[yAxis]} (${AXIS_UNITS[yAxis]})`}
            formatX={(value) => formatAxis(xAxis, value)}
            formatY={(value) => formatAxis(yAxis, value)}
          />
        </ChartFigure>
      </div>

      <div className={`overflow-x-auto ${PIXEL_PANEL}`}>
        <table className="w-full min-w-[900px] text-left text-sm">
          <caption className="px-3 pt-3 text-left text-sm font-semibold">
            자치구별 지표와 정규화 점수
            <span className="ml-2 text-xs font-normal text-muted-foreground">범죄율: 인구 10만 명당 · CCTV 밀도: 인구 1천 명당</span>
          </caption>
          <thead className="text-xs text-muted-foreground">
            <tr className="border-b border-border">
              <th scope="col" className="px-3 py-2 font-medium">순위</th>
              <th scope="col" className="px-3 py-2 font-medium">자치구</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">범죄율</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">CCTV 밀도</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">검거율</th>
              {SCORE_COLUMNS.map(({ key, weight }) => (
                <th key={key} scope="col" className="px-3 py-2 text-right font-medium">
                  {WEIGHT_LABELS[weight]}
                </th>
              ))}
              <th scope="col" className="px-3 py-2 text-right font-medium text-foreground">수요 점수</th>
            </tr>
          </thead>
          <tbody>
            {ranked.map((item) => (
              <tr key={item.district} className={`border-b border-border last:border-0 ${topDistricts.has(item.district) ? "bg-pink-400/10" : ""}`}>
                <td className="px-3 py-2 tabular-nums">{item.rank}</td>
                <th scope="row" className="px-3 py-2 font-medium">{item.district}</th>
                <td className="px-3 py-2 text-right tabular-nums">{formatDecimal(item.crime_rate, 1)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{formatDecimal(item.cctv_density, 2)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{formatPercent(item.arrest_rate)}</td>
                {SCORE_COLUMNS.map(({ key }) => (
                  <td key={key} className="px-3 py-2 text-right tabular-nums">{Number(item[key]).toFixed(3)}</td>
                ))}
                <td className="px-3 py-2 text-right font-semibold tabular-nums">{item.demand_score.toFixed(3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <ChartFigure
          title="범죄 유형별 히트맵"
          description={
            <>
              테두리가 노란 칸은 검거가 발생보다 많은 경우입니다({exceededCount}칸). 이전 연도 사건 검거가 포함될 수 있어 원본 값을 그대로 표시합니다.
            </>
          }
        >
          <div className="mb-3 flex items-center gap-2">
            <Label htmlFor="cctv-heat-mode" className="text-xs text-muted-foreground">표시 값</Label>
            <select
              id="cctv-heat-mode"
              value={heatMode}
              onChange={(event) => setHeatMode(event.target.value === "occurrence_count" ? "occurrence_count" : "arrest_rate")}
              className={selectClass}
            >
              <option value="arrest_rate">검거율</option>
              <option value="occurrence_count">발생 건수</option>
            </select>
          </div>
          <Heatmap
            label={`자치구 × 범죄 유형 ${heatMode === "arrest_rate" ? "검거율" : "발생 건수"} 히트맵`}
            rows={ranked.map((item) => ({ key: item.district, label: item.district }))}
            columns={CRIME_TYPES.map((type) => ({ key: type, label: CRIME_TYPE_LABELS[type] ?? type }))}
            cell={(district, type) => {
              const cell = cellMap.get(`${district}|${type}`);
              if (!cell) return { text: "—", intensity: null, title: `${district} ${type} 값 없음` };
              const title = `${district} ${CRIME_TYPE_LABELS[type] ?? type} · 발생 ${formatNumber(cell.occurrence_count)} · 검거 ${formatNumber(cell.arrest_count)} · 검거율 ${formatPercent(cell.arrest_rate)}`;
              if (heatMode === "occurrence_count") {
                const max = occurrenceMax.get(type) ?? 0;
                return { text: formatNumber(cell.occurrence_count), intensity: max > 0 ? cell.occurrence_count / max : 0, title };
              }
              return {
                text: formatPercent(cell.arrest_rate, 0),
                intensity: cell.arrest_rate,
                title,
                flagged: cell.exceeds_occurrence,
              };
            }}
          />
        </ChartFigure>

        <ChartFigure title="지표 상관관계 (Pearson)" description="분홍: 양의 상관 · 파랑: 음의 상관. 상관은 인과를 뜻하지 않습니다.">
          <Heatmap
            diverging
            label="지표 간 Pearson 상관계수 행렬"
            rows={correlationKeys.map((key) => ({ key, label: METRIC_LABELS[key] ?? key }))}
            columns={correlationKeys.map((key) => ({ key, label: METRIC_LABELS[key] ?? key }))}
            cell={(x, y) => {
              const value = correlationMap.get(`${x}|${y}`) ?? null;
              return {
                text: value === null ? "—" : value.toFixed(2),
                intensity: value,
                title: `${METRIC_LABELS[x] ?? x} · ${METRIC_LABELS[y] ?? y}: ${value === null ? "계산 불가" : value.toFixed(3)}`,
              };
            }}
          />
        </ChartFigure>
      </div>
    </div>
  );
}
