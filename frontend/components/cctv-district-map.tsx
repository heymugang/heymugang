"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { PIXEL_PANEL } from "@/components/cctv-charts";
import type { CctvMetrics } from "@/lib/cctv-types";

type PoliceStation = {
  name: string;
  district: string;
  lat: number;
  lng: number;
};

type Point = [number, number];
type Polygon = Point[][];
type District = CctvMetrics["districts"][number];

type Boundary = {
  features: {
    properties: { name: string };
    geometry:
      | { type: "Polygon"; coordinates: Polygon }
      | { type: "MultiPolygon"; coordinates: Polygon[] };
  }[];
};

const COLORS = ["#ddd6fe", "#c4b5fd", "#a78bfa", "#7c3aed", "#4c1d95"];

const METRICS = [
  { label: "범죄 건수 (2025)", unit: "건", value: (d: District) => d.crime_count },
  { label: "인구 1만 명당 범죄", unit: "건", value: (d: District) => d.population > 0 ? d.crime_count / d.population * 10000 : 0 },
  { label: "검거 건수 (2025)", unit: "건", value: (d: District) => d.arrest_count },
  { label: "CCTV 수 (2026.6)", unit: "대", value: (d: District) => d.cctv_count },
  { label: "인구 (2025)", unit: "명", value: (d: District) => d.population },
];

export function CctvDistrictMap() {
  const [data, setData] = useState<{ geo: Boundary; metrics: CctvMetrics } | null>(null);
  const [stations, setStations] = useState<PoliceStation[]>([]);
  const [stationError, setStationError] = useState(false);
  const [selected, setSelected] = useState("");
  const [metric, setMetric] = useState(0);
  const [error, setError] = useState(false);

  useEffect(() => {
    Promise.all([
      api<Boundary>("/cctv/district-boundaries"),
      api<CctvMetrics>("/cctv/metrics")
    ]).then(([geo, metrics]) => setData({ geo, metrics }))
      .catch(() => setError(true));
  }, []);

  useEffect(() => {
    fetch("/seoul-police-stations.json")
      .then(response => {
        if (!response.ok) throw new Error("Station data unavailable");
        return response.json();
      })
      .then(data => setStations(data.stations))
      .catch(() => setStationError(true));
  }, []);

  const shape = useMemo(() => {
    if (!data) return null;

    const features = data.geo.features.map(f => ({
      name: f.properties.name,
      rings: f.geometry.type === "Polygon"
        ? f.geometry.coordinates
        : f.geometry.coordinates.flat()
    }));

    let left = Infinity, right = -Infinity;
    let top = -Infinity, bottom = Infinity;

    for (const f of features) {
      for (const ring of f.rings) {
        for (const [lng, lat] of ring) {
          left = Math.min(left, lng);
          right = Math.max(right, lng);
          top = Math.max(top, lat);
          bottom = Math.min(bottom, lat);
        }
      }
    }

    const ratio = Math.cos((top + bottom) / 2 * Math.PI / 180);
    const scale = 640 / ((right - left) * ratio);

    return {
      project: (lng: number, lat: number) => [
        10 + (lng - left) * ratio * scale,
        10 + (top - lat) * scale
      ],
      height: (top - bottom) * scale + 20,
      paths: features.map(f => ({
        name: f.name,
        path: f.rings.map(ring => "M" + ring.map(([lng, lat]) =>
          `${10 + (lng - left) * ratio * scale},${10 + (top - lat) * scale}`
        ).join("L") + "Z").join(" ")
      }))
    };
  }, [data]);

  if (error) return <p>자치구 지도를 불러오지 못했습니다.</p>;
  if (!data || !shape) return <p>자치구 지도 로딩 중...</p>;

  const districts = data.metrics.districts;
  const district = districts.find(d => d.district === selected) ?? districts[0];
  const active = METRICS[metric];
  const values = districts.map(active.value);

  return (
    <section className={`space-y-4 p-4 ${PIXEL_PANEL}`}>
      <h3 className="font-bold">서울시 자치구별 지표 지도</h3>

      <div className="grid gap-4 md:grid-cols-[1fr_210px]">
        <svg viewBox={`0 0 660 ${shape.height}`}
          aria-label="서울시 25개 자치구 지도"
          className="w-full">

          {shape.paths.map(f => {
            const row = districts.find(d => d.district === f.name);
            const value = row ? active.value(row) : 0;
            const color = Math.min(4, Math.floor(
              values.filter(v => v < value).length * 5 / Math.max(values.length, 1)
            ));

            return (
              <path key={f.name}
                d={f.path}
                fillRule="evenodd"
                fill={COLORS[color]}
                stroke="#ffffff"
                strokeWidth={1}
                className="cursor-pointer"
                tabIndex={0}
                role="button"
                aria-label={f.name}
                onMouseEnter={() => setSelected(f.name)}
                onFocus={() => setSelected(f.name)}
                onClick={() => setSelected(f.name)}
                onKeyDown={e => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSelected(f.name);
                  }
                }}
              />
            );
          })}

          {district && (
            <path
              d={shape.paths.find(f => f.name === district.district)?.path}
              fill="none"
              stroke="#f9a8d4"
              strokeWidth={3}
              pointerEvents="none"
            />
          )}
          {stations.map(station => {
            const [x, y] = shape.project(station.lng, station.lat);

            return (
              <circle
                key={station.name}
                cx={x}
                cy={y}
                r={4}
                fill="#151022"
                stroke="#ffffff"
                strokeWidth={1.5}
                className="cursor-pointer"
                onMouseEnter={() => setSelected(station.district)}
                onClick={() => setSelected(station.district)}
              >
                <title>{station.name}경찰서</title>
              </circle>
            );
          })}
        </svg>

        {district && (
          <div className="space-y-3 border border-violet-400/40 p-3">
            <h4 className="text-lg font-bold text-violet-400">{district.district}</h4>

            {METRICS.map((item, i) => (
              <button key={item.label}
                type="button"
                aria-pressed={metric === i}
                onClick={() => setMetric(i)}
                className={`block w-full p-2 text-left ${metric === i ? "bg-violet-500/15" : ""}`}>
                <div className="flex justify-between gap-2 text-xs">
                  <span>{item.label}</span>
                  <span>{item.value(district).toLocaleString("ko-KR", { maximumFractionDigits: 1 })}{item.unit}</span>
                </div>

                <div className="mt-2 h-2 bg-muted">
                  <div className={metric === i ? "h-full bg-violet-500" : "h-full bg-slate-400"}
                    style={{ width: `${item.value(district) / Math.max(1, ...districts.map(item.value)) * 100}%` }} />
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="flex items-center gap-1 text-xs text-muted-foreground">
        낮음
        {COLORS.map(color => <span key={color} className="h-3 w-6" style={{ background: color }} />)}
        높음
        <span className="ml-4 text-sm">● 경찰서 위치</span>
      </div>
      <p className="text-xs text-muted-foreground">
        오른쪽 지표를 선택하면 지도 색상이 변경됩니다. 범죄·인구 2025년, CCTV 2026년 6월 기준입니다.
      </p>
      <p className="text-xs text-muted-foreground">
        {stationError ? "경찰서 위치 로딩 실패" : `경찰서 ${stations.length}개`}
        {" · "}
        <a href="https://www.openstreetmap.org/copyright"
          target="_blank" rel="noopener noreferrer" className="underline">
          © OpenStreetMap contributors (ODbL)
        </a>
      </p>
    </section>
  );
}
