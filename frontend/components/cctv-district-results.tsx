"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { PIXEL_PANEL } from "@/components/cctv-charts";
import {
  formatNumber, formatPercent, strategyLabel,
  type AllocationResult, type CctvMetrics
} from "@/lib/cctv-types";

export function CctvDistrictResults({ allocation }: {
  allocation: AllocationResult;
}) {
  const [metrics, setMetrics] = useState<CctvMetrics | null>(null);

  useEffect(() => {
    api<CctvMetrics>("/cctv/metrics")
      .then(setMetrics)
      .catch(() => setMetrics(null));
  }, []);

  const rows = [...allocation.result.allocations].sort(
    (a, b) => b.allocated_count - a.allocated_count || a.demand_rank - b.demand_rank
  );

  // 실습용 로그 회귀: CCTV 밀도와 검거율의 관계
  const samples = (metrics?.districts ?? []).flatMap(d =>
    d.population > 0 && d.arrest_rate !== null
      ? [{ x: Math.log1p(d.cctv_count / d.population * 1000), y: d.arrest_rate }]
      : []
  );

  const n = samples.length;
  const mx = samples.reduce((sum, p) => sum + p.x, 0) / Math.max(n, 1);
  const my = samples.reduce((sum, p) => sum + p.y, 0) / Math.max(n, 1);
  const variance = samples.reduce((sum, p) => sum + (p.x - mx) ** 2, 0);
  const covariance = samples.reduce((sum, p) => sum + (p.x - mx) * (p.y - my), 0);
  const slope = n > 2 && variance > 0 ? covariance / variance : null;

  return (
    <section className={`space-y-3 p-4 ${PIXEL_PANEL}`}>
      <div className="flex flex-wrap justify-between gap-2">
        <h3 className="font-bold">자치구별 CCTV 배분 결과</h3>
        <span className="text-sm text-violet-400">
          {allocation.plan_year}년 · {strategyLabel(allocation.result.strategy)} · {formatNumber(allocation.total_units)}대
        </span>
      </div>

      <div className="max-h-[360px] overflow-auto">
        <table className="w-full min-w-[620px] text-sm">
          <thead className="sticky top-0 bg-muted">
            <tr>
              {["순위", "자치구", "현재 CCTV", "신규 배분", "배분 후 CCTV", "예상 검거율"].map(label => (
                <th key={label} className="p-3 text-left">{label}</th>
              ))}
            </tr>
          </thead>

          <tbody>
            {rows.map((row, i) => {
              const d = metrics?.districts.find(d => d.district === row.district);
              const before = d?.arrest_rate ?? null;
              const after = d && d.population > 0 && before !== null && slope !== null
                ? Math.max(0, before + slope * (
                    Math.log1p(row.cctv_count_after / d.population * 1000) -
                    Math.log1p(row.cctv_count / d.population * 1000)
                  ))
                : null;

              return (
                <tr key={row.district} className="border-b border-border hover:bg-violet-400/10">
                  <td className="p-3">{i + 1}</td>
                  <td className="p-3 font-semibold">{row.district}</td>
                  <td className="p-3">{formatNumber(row.cctv_count)}대</td>
                  <td className="p-3 font-bold text-violet-400">+{formatNumber(row.allocated_count)}대</td>
                  <td className="p-3">{formatNumber(row.cctv_count_after)}대</td>
                  <td className="p-3 whitespace-nowrap">
                    {formatPercent(before, 2)} → {formatPercent(after, 2)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <p className="text-xs text-muted-foreground">
        예상 검거율은 CCTV 밀도와 검거율의 로그 회귀를 이용한 실습용 추정치이며 실제 설치 효과를 보장하지 않습니다.
      </p>
    </section>
  );
}
