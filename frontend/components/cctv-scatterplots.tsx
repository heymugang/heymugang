"use client";

import { CctvChartZoom } from "@/components/cctv-chart-zoom";

import { useEffect, useState } from "react";
import { ScatterPlot, PIXEL_PANEL } from "@/components/cctv-charts";
import { api } from "@/lib/api";
import { type CctvMetrics } from "@/lib/cctv-types";

type District = CctvMetrics["districts"][number];
type Axis = { label: string; value: (d: District) => number | null };

const MENUS = [
  "범죄 유형 간 관계",
  "인구·CCTV와 발생",
  "인구·CCTV와 검거율",
  "인구 보정 전후"
];

export function CctvScatterplots() {
  const [data, setData] = useState<CctvMetrics | null>(null);
  const [menu, setMenu] = useState(0);
  const [error, setError] = useState(false);

  useEffect(() => {
    api<CctvMetrics>("/cctv/metrics")
      .then(setData)
      .catch(() => setError(true));
  }, []);

  if (error) return <p>데이터를 불러오지 못했습니다.</p>;
  if (!data) return <p>데이터를 불러오는 중입니다.</p>;

  const cells = new Map(data.crime_types.map(c => [
    `${c.district}|${c.crime_type}`, c
  ]));

  const crime = (type: string, label: string): Axis => {
    const max = Math.max(1, ...data.crime_types
      .filter(c => c.crime_type === type)
      .map(c => c.occurrence_count));
    return {
      label: label + " 발생 지수",
      value: d => {
        const c = cells.get(`${d.district}|${type}`);
        return c ? c.occurrence_count / max : null;
      }
    };
  };

  const rate = (type: string, label: string): Axis => ({
    label: label + " 검거율(%)",
    value: d => {
      const value = cells.get(`${d.district}|${type}`)?.arrest_rate;
      return value == null ? null : value * 100;
    }
  });

  const population: Axis = { label: "인구수", value: d => d.population };
  const cctv: Axis = { label: "CCTV 대수", value: d => d.cctv_count };
  const robbery = crime("robbery", "강도");
  const murder = crime("murder", "살인");
  const violence = crime("violence", "폭력");

  const axes = [robbery, murder, violence];

  const groups: [Axis, Axis][][] = [
    axes.flatMap((y, i) => axes.slice(i).map(x => [x, y] as [Axis, Axis])),
    [murder, robbery].flatMap(y =>
      [population, cctv].map(x => [x, y] as [Axis, Axis])),
    [rate("murder", "살인"), rate("violence", "폭력")].flatMap(y =>
      [population, cctv].map(x => [x, y] as [Axis, Axis])),
    [
      [cctv, { label: "범죄 발생 건수", value: d => d.crime_count }],
      [
        { label: "인구 1천 명당 CCTV", value: d => d.cctv_density },
        { label: "인구 1만 명당 범죄", value: d => d.population > 0 ? d.crime_count / d.population * 10000 : null }
      ]
    ]
  ];

  const format = (v: number) => v.toLocaleString("ko-KR", {
    maximumFractionDigits: 2,
    notation: "compact"
  });

  return (
    <div className={`space-y-4 p-4 ${PIXEL_PANEL}`}>
      <div className="flex flex-wrap gap-2">
        {MENUS.map((label, i) => (
          <button key={label} type="button"
            aria-pressed={menu === i}
            onClick={() => setMenu(i)}
            className={`border px-3 py-2 text-sm ${menu === i ? "bg-violet-600 text-white" : "border-border"}`}>
            {label}
          </button>
        ))}
      </div>

      <p className="text-sm text-muted-foreground">
        점 하나는 자치구 한 곳입니다. 상관관계가 인과관계를 뜻하지는 않습니다.
      </p>

      <div className={`grid gap-3 md:grid-cols-2`}>
        {groups[menu].map(([x, y], i) => {
          const points = data.districts.flatMap(d => {
            const a = x.value(d);
            const b = y.value(d);
            return a == null || b == null ? [] : [{ label: d.district, x: a, y: b }];
          });

          if (x === y) {
            const bins = [0, 0, 0, 0, 0];
            points.forEach(p => bins[Math.max(0, Math.min(4, Math.floor(p.x * 5)))]++);
            return (
              <div key={i} className="border p-3">
                <p className="text-xs">{x.label} 분포</p>
                <div className="flex h-36 items-end gap-2">
                  {bins.map((n, j) => (
                    <div key={j} title={`${n}개 구`}
                      className="flex-1 bg-violet-500"
                      style={{ height: `${n / Math.max(...bins, 1) * 100}%` }} />
                  ))}
                </div>
                <div className="flex justify-between text-xs"><span>0</span><span>1</span></div>
              </div>
            );
          }

          return (
            <div key={i} className="border p-2">
              <p className="px-2 py-2 text-sm font-semibold">{x.label} / {y.label}</p>
              <CctvChartZoom>
<ScatterPlot regression points={points}
                xLabel={x.label} yLabel={y.label}
                formatX={format} formatY={format} />
</CctvChartZoom>
            </div>
          );
        })}
      </div>
    </div>
  );
}
