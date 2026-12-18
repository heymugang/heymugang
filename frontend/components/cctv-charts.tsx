import type { ReactNode } from "react";
import { Check, CircleAlert, Info } from "lucide-react";
import { formatNumber, strategyLabel, type StrategyName, type StrategyResult, type ValidationCheck } from "@/lib/cctv-types";

// 외부 차트 라이브러리 없이 HTML·SVG 로 그리는 CCTV 화면용 차트입니다. 값은 백엔드 응답을 그대로 표시합니다.

// 픽셀 감성 패널: 둥근 모서리 없이 굵은 테두리 + 라벤더 계단식 그림자
export const PIXEL_PANEL =
  "border-2 border-foreground/80 bg-card shadow-[4px_4px_0_0_oklch(0.7_0.15_295/0.7)]";

const SEQUENTIAL = (alpha: number) => `oklch(0.68 0.17 295 / ${alpha.toFixed(3)})`;
const POSITIVE = (alpha: number) => `oklch(0.72 0.17 350 / ${alpha.toFixed(3)})`;
const NEGATIVE = (alpha: number) => `oklch(0.7 0.13 240 / ${alpha.toFixed(3)})`;

export function ChartFigure({ title, description, children }: { title: string; description?: ReactNode; children: ReactNode }) {
  return (
    <figure className={`min-w-0 rounded-none p-4 ${PIXEL_PANEL}`}>
      <figcaption className="mb-3">
        <h3 className="font-semibold">{title}</h3>
        {description && <p className="mt-1 text-xs text-muted-foreground">{description}</p>}
      </figcaption>
      {children}
    </figure>
  );
}

export type BarItem = { label: string; value: number; display: string; highlight?: boolean; title?: string };

export function BarList({ items, max, label }: { items: BarItem[]; max?: number; label: string }) {
  const top = max ?? Math.max(...items.map((item) => item.value), 0);
  return (
    <ul aria-label={label} className="space-y-1.5">
      {items.map((item) => (
        <li
          key={item.label}
          title={item.title ?? `${item.label} ${item.display}`}
          className="grid grid-cols-[4.5rem_1fr_3.75rem] items-center gap-2 text-xs sm:grid-cols-[5.5rem_1fr_4.5rem] sm:text-sm"
        >
          <span className="truncate">{item.label}</span>
          <div aria-hidden="true" className="h-3.5 bg-muted">
            <div
              className={`h-full ${item.highlight ? "bg-pink-400 dark:bg-pink-400" : "bg-violet-400 dark:bg-violet-400"}`}
              style={{ width: `${top > 0 ? Math.max((item.value / top) * 100, 0) : 0}%` }}
            />
          </div>
          <span className="text-right tabular-nums">{item.display}</span>
        </li>
      ))}
    </ul>
  );
}

export type ScatterPoint = { label: string; x: number; y: number; highlight?: boolean };

const PLOT = { width: 600, height: 360, left: 56, right: 16, top: 16, bottom: 44 };

function ticks(min: number, max: number, count = 5) {
  return Array.from({ length: count }, (_, index) => min + ((max - min) * index) / (count - 1));
}

export function ScatterPlot({
  points,
  xLabel,
  yLabel,
  formatX,
  formatY,
  regression = false,
}: {
  points: ScatterPoint[];
  xLabel: string;
  yLabel: string;
  formatX: (value: number) => string;
  formatY: (value: number) => string;
  regression?: boolean;
}) {
  if (points.length === 0) {
    return <p className="text-sm text-muted-foreground">표시할 값이 없습니다.</p>;
  }
  const xs = points.map((point) => point.x);
  const ys = points.map((point) => point.y);
  const n = points.length;
  const mx = xs.reduce((a, b) => a + b, 0) / n;
  const my = ys.reduce((a, b) => a + b, 0) / n;

  const sxx = xs.reduce((sum, x) => sum + (x - mx) ** 2, 0);
  const syy = ys.reduce((sum, y) => sum + (y - my) ** 2, 0);
  const sxy = points.reduce((sum, p) => sum + (p.x - mx) * (p.y - my), 0);

  const r = sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : null;
  const slope = sxx > 0 ? sxy / sxx : 0;
  const predict = (x: number) => my + slope * (x - mx);

  const residual = points.reduce((sum, p) => sum + (p.y - predict(p.x)) ** 2, 0);
  const tValues = [0, 12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069];

  const band = regression && n > 2 && sxx > 0
    ? Array.from({ length: 40 }, (_, i) => {
        const x = Math.min(...xs) + (Math.max(...xs) - Math.min(...xs)) * i / 39;
        const margin = (tValues[n - 2] ?? 2) *
          Math.sqrt(residual / (n - 2)) *
          Math.sqrt(1 / n + (x - mx) ** 2 / sxx);
        return { x, low: predict(x) - margin, high: predict(x) + margin };
      })
    : [];

  const pad = (low: number, high: number) => {
    const span = high - low || Math.abs(high) || 1;
    return [low - span * 0.08, high + span * 0.08] as const;
  };
  const [xMin, xMax] = pad(Math.min(...xs), Math.max(...xs));
  const [yMin, yMax] = pad(Math.min(...ys, ...band.map(p => p.low)), Math.max(...ys, ...band.map(p => p.high)));
  const innerWidth = PLOT.width - PLOT.left - PLOT.right;
  const innerHeight = PLOT.height - PLOT.top - PLOT.bottom;
  const sx = (value: number) => PLOT.left + ((value - xMin) / (xMax - xMin)) * innerWidth;
  const sy = (value: number) => PLOT.top + innerHeight - ((value - yMin) / (yMax - yMin)) * innerHeight;

  return (
    <svg
      viewBox={`0 0 ${PLOT.width} ${PLOT.height}`}
      role="img"
      aria-label={`${xLabel}(가로)과 ${yLabel}(세로) 산점도, 자치구 ${points.length}곳`}
      className="h-auto w-full text-foreground"
    >
      {ticks(yMin, yMax).map((tick) => (
        <g key={`y-${tick}`}>
          <line x1={PLOT.left} x2={PLOT.width - PLOT.right} y1={sy(tick)} y2={sy(tick)} stroke="currentColor" strokeOpacity={0.15} />
          <text x={PLOT.left - 6} y={sy(tick) + 4} textAnchor="end" fontSize={14} fill="currentColor">
            {formatY(tick)}
          </text>
        </g>
      ))}
      {ticks(xMin, xMax).map((tick) => (
        <g key={`x-${tick}`}>
          <line y1={PLOT.top} y2={PLOT.top + innerHeight} x1={sx(tick)} x2={sx(tick)} stroke="currentColor" strokeOpacity={0.15} />
          <text x={sx(tick)} y={PLOT.top + innerHeight + 16} textAnchor="middle" fontSize={14} fill="currentColor">
            {formatX(tick)}
          </text>
        </g>
      ))}
      <text x={PLOT.left + innerWidth / 2} y={PLOT.height - 6} textAnchor="middle" fontSize={15} fill="currentColor">
        {xLabel}
      </text>
      <text
        x={14}
        y={PLOT.top + innerHeight / 2}
        textAnchor="middle"
        fontSize={15}
        fill="currentColor"
        transform={`rotate(-90 14 ${PLOT.top + innerHeight / 2})`}
      >
        {yLabel}
      </text>
      {band.length > 0 && (
        <>
          <polygon
            points={[
              ...band.map(p => `${sx(p.x)},${sy(p.high)}`),
              ...[...band].reverse().map(p => `${sx(p.x)},${sy(p.low)}`)
            ].join(" ")}
            fill="#a78bfa" opacity={0.18}
          />
          <polyline
            points={band.map(p => `${sx(p.x)},${sy(predict(p.x))}`).join(" ")}
            fill="none" stroke="#c084fc" strokeWidth={2.5}
          />
        </>
      )}
      {regression && (
        <text x={PLOT.left + 8} y={PLOT.top + 15}
          fontSize={16} fill="currentColor">
          r = {r === null ? "-" : r.toFixed(2)}
        </text>
      )}
      {points.map((point) => (
        <g key={point.label}>
          <rect
            x={sx(point.x) - 5}
            y={sy(point.y) - 5}
            width={10}
            height={10}
            shapeRendering="crispEdges"
            className={point.highlight ? "fill-pink-400" : "fill-violet-400"}
            stroke="var(--foreground)"
            strokeOpacity={0.6}
          >
            <title>{`${point.label} · ${xLabel} ${formatX(point.x)} · ${yLabel} ${formatY(point.y)}`}</title>
          </rect>
          {point.highlight && (
            <text x={sx(point.x) + 8} y={sy(point.y) - 7} fontSize={14} className="fill-foreground">
              {point.label}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}

export type HeatCell = { text: string; intensity: number | null; title: string; flagged?: boolean };

// intensity: 순차형은 0~1, 발산형(diverging)은 -1~1 입니다. null 은 값 없음.
export function Heatmap({
  rows,
  columns,
  cell,
  diverging = false,
  label,
}: {
  rows: { key: string; label: string }[];
  columns: { key: string; label: string }[];
  cell: (row: string, column: string) => HeatCell;
  diverging?: boolean;
  label: string;
}) {
  const color = (intensity: number | null) => {
    if (intensity === null) return "transparent";
    if (!diverging) return SEQUENTIAL(0.12 + 0.78 * Math.min(Math.max(intensity, 0), 1));
    const alpha = 0.1 + 0.8 * Math.min(Math.abs(intensity), 1);
    return intensity >= 0 ? POSITIVE(alpha) : NEGATIVE(alpha);
  };

  return (
    <div className="overflow-x-auto">
      <table aria-label={label} className="w-full min-w-max border-separate border-spacing-0.5 text-xs">
        <thead>
          <tr>
            <th scope="col" className="sticky left-0 bg-card" />
            {columns.map((column) => (
              <th key={column.key} scope="col" className="px-1.5 py-1 font-medium whitespace-nowrap text-muted-foreground">
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key}>
              <th scope="row" className="sticky left-0 bg-card pr-2 text-left font-medium whitespace-nowrap">
                {row.label}
              </th>
              {columns.map((column) => {
                const value = cell(row.key, column.key);
                return (
                  <td
                    key={column.key}
                    title={value.title}
                    style={{ backgroundColor: color(value.intensity) }}
                    className={`min-w-12 px-1.5 py-1.5 text-center tabular-nums ${value.flagged ? "outline-2 -outline-offset-2 outline-amber-400" : ""}`}
                  >
                    {value.text}
                    {value.flagged && <span className="sr-only"> (검거 건수가 발생 건수보다 많음)</span>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// 검증 체인(입력 조건·배분 결과) 결과 목록
export function CheckPanel({ title, checks }: { title: string; checks: ValidationCheck[] }) {
  return (
    <section aria-label={title} className={`p-4 ${PIXEL_PANEL}`}>
      <h3 className="font-semibold">{title}</h3>
      <ul className="mt-2 grid gap-1.5 text-sm sm:grid-cols-2 lg:grid-cols-3">
        {checks.map((check) => (
          <li key={check.name} className="flex items-start gap-2">
            {check.passed ? (
              <Check aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-emerald-500" />
            ) : check.required ? (
              <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-destructive" />
            ) : (
              <Info aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-amber-500" />
            )}
            <span>
              <span className="sr-only">{check.passed ? "통과" : "미통과"}: </span>
              {check.detail}
              {!check.required && <span className="ml-1 text-xs text-muted-foreground">(참고)</span>}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

// 같은 조건에서 실행한 5개 알고리즘의 목적함수·배분 범위 비교
export function AlgorithmComparison({ comparisons, selected }: { comparisons: StrategyResult[]; selected: StrategyName }) {
  const top = Math.max(...comparisons.map((item) => item.objective_value), 0);
  return (
    <ChartFigure title="알고리즘별 배분 결과 비교" description="같은 조건에서 5개 알고리즘을 실행한 결과입니다. 목적함수가 클수록 수요가 높은 구에 많이 배분됩니다.">
      <ul aria-label="알고리즘별 목적함수" className="space-y-2">
        {comparisons.map((item) => {
          const order = item.checks.find((check) => check.name === "demand_order");
          return (
            <li
              key={item.strategy}
              className={`grid gap-1 border-2 p-2.5 text-sm ${item.strategy === selected ? "border-violet-400 bg-violet-400/10" : "border-border"}`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold">{strategyLabel(item.strategy)}</span>
                <span className="tabular-nums">{item.objective_value.toFixed(2)}</span>
              </div>
              <div aria-hidden="true" className="h-2.5 bg-muted">
                <div className="h-full bg-violet-400" style={{ width: `${top > 0 ? (item.objective_value / top) * 100 : 0}%` }} />
              </div>
              <p className="text-xs text-muted-foreground">
                구별 {item.min_allocated}~{item.max_allocated}대 · 총 {formatNumber(item.total_allocated)}대
                {order && ` · ${order.detail}`} · {item.is_valid ? "제약조건 충족" : "제약조건 위반"}
              </p>
            </li>
          );
        })}
      </ul>
    </ChartFigure>
  );
}
