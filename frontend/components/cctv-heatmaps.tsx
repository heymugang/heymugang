"use client";

import { CctvChartZoom } from "@/components/cctv-chart-zoom";

import { useEffect, useState } from "react";
import { Heatmap, PIXEL_PANEL } from "@/components/cctv-charts";
import { api } from "@/lib/api";
import { CRIME_TYPE_LABELS, formatPercent, type CctvMetrics } from "@/lib/cctv-types";

const TYPES = ["sexual_assault", "robbery", "murder", "theft", "violence"];

export function CctvHeatmaps() {
  const [data, setData] = useState<CctvMetrics | null>(null);
  const [mode, setMode] = useState("rate");
  const [error, setError] = useState(false);

  useEffect(() => {
    api<CctvMetrics>("/cctv/metrics")
      .then(setData)
      .catch(() => setError(true));
  }, []);

  if (error) return <p>데이터를 불러오지 못했습니다.</p>;
  if (!data) return <p>데이터를 불러오는 중입니다.</p>;

  const cells = new Map(data.crime_types.map(c => [`${c.district}|${c.crime_type}`, c]));
  const maxima = new Map(TYPES.map(type => [
    type,
    Math.max(1, ...data.crime_types.filter(c => c.crime_type === type).map(c => c.occurrence_count))
  ]));

  function index(district: string, type: string) {
    const cell = cells.get(`${district}|${type}`);
    return cell ? cell.occurrence_count / (maxima.get(type) ?? 1) : null;
  }

  function average(district: string) {
    const values = TYPES.map(type => index(district, type));
    if (values.some(v => v === null)) return null;
    return values.reduce<number>((sum, v) => sum + (v ?? 0), 0) / TYPES.length;
  }

  const rows = [...data.districts].sort((a, b) =>
    mode === "rate"
      ? (b.arrest_rate ?? -1) - (a.arrest_rate ?? -1)
      : (average(b.district) ?? -1) - (average(a.district) ?? -1)
  );

  return (
    <div className={`space-y-4 p-4 ${PIXEL_PANEL}`}>
      <div className="flex flex-wrap gap-2">
        {[
          { id: "rate", label: "유형별 검거율" },
          { id: "index", label: "유형별 발생 지수" },
        ].map(item => (
          <button key={item.id}
            type="button"
            aria-pressed={mode === item.id}
            onClick={() => setMode(item.id)}
            className={`border px-3 py-2 text-sm ${mode === item.id ? "bg-violet-600 text-white" : "border-border"}`}>
            {item.label}
          </button>
        ))}
      </div>

      <p className="text-sm text-muted-foreground">
        {mode === "rate"
          ? "검거율은 100%를 초과하는 경우에도 원본 수치를 유지합니다."
          : "범죄 유형별 최대 발생 건수를 1로 정규화하고 종합 지수를 계산합니다."}
      </p>

      <CctvChartZoom>
<Heatmap
        label="서울 25개 자치구 범죄 분석"
        rows={rows.map(d => ({ key: d.district, label: d.district }))}
        columns={[
          ...TYPES.map(type => ({ key: type, label: CRIME_TYPE_LABELS[type] ?? type })),
          { key: "total", label: "종합" }
        ]}
        cell={(district, type) => {
          const c = cells.get(`${district}|${type}`);
          const row = rows.find(d => d.district === district);
          const value = mode === "rate"
            ? (type === "total" ? row?.arrest_rate : c?.arrest_rate)
            : (type === "total" ? average(district) : index(district, type));

          return {
            text: value == null ? "-" : mode === "rate" ? formatPercent(value, 1) : value.toFixed(2),
            intensity: value ?? null,
            title: `${district} ${type}`,
            flagged: mode === "rate" && (value ?? 0) > 1,
          };
        }}
      />
</CctvChartZoom>
    </div>
  );
}
