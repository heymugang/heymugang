"use client";

import { useEffect, useState } from "react";
import { CircleAlert, RotateCw } from "lucide-react";
import { PIXEL_PANEL } from "@/components/cctv-charts";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import {
  STRATEGIES,
  formatNumber,
  strategyLabel,
  type AllocationMap,
  type AllocationRequest,
  type StrategyName,
} from "@/lib/cctv-types";

type Loaded = { key: string; map: AllocationMap | null; error: string | null };

async function fetchMap(request: AllocationRequest): Promise<Omit<Loaded, "key">> {
  try {
    return { map: await api<AllocationMap>("/cctv/map", request), error: null };
  } catch (caught) {
    if (caught instanceof ApiError && caught.status === 422) return { map: null, error: "배분 조건을 확인해 주세요." };
    return { map: null, error: caught instanceof Error ? caught.message : "지도를 불러오지 못했습니다." };
  }
}

// 08 지도 시각화: 선택한 알고리즘의 실제 배분 결과(POST /cctv/map)를 Folium 단계구분도로 표시합니다.
// active: 08 단계가 화면에 보이는지. 숨겨진(display:none) iframe 에서 Leaflet 을 초기화하면 크기가 0 이라
// 서울 범위를 맞추지 못하므로, 보일 때만 iframe 을 만듭니다(HTML 응답은 유지).
export function CctvMap({
  request,
  active,
  onStrategyChange,
}: {
  request: AllocationRequest;
  active: boolean;
  onStrategyChange: (strategy: StrategyName) => void;
}) {
  const [reload, setReload] = useState(0);
  const requestKey = `${JSON.stringify(request)}#${reload}`;
  const [loaded, setLoaded] = useState<Loaded | null>(null);

  useEffect(() => {
    let active = true;
    const body = JSON.parse(requestKey.slice(0, requestKey.lastIndexOf("#"))) as AllocationRequest;
    void fetchMap(body).then((outcome) => {
      if (active) setLoaded({ key: requestKey, ...outcome });
    });
    return () => {
      active = false;
    };
  }, [requestKey]);

  const pending = loaded?.key !== requestKey;
  const map = loaded?.map ?? null;

  return (
    <div className="grid gap-4">
      <div className={`grid gap-3 p-4 ${PIXEL_PANEL}`}>
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <h3 className="font-semibold">알고리즘별 배분 지도</h3>
            <p className="mt-1 text-xs text-muted-foreground">
              총 {formatNumber(request.total_units)}대 · 구별 {request.min_units}~{request.max_units}대 조건은 07 최적화 알고리즘에서 마지막으로 실행한 값을 씁니다.
            </p>
          </div>
        </div>
        <div role="group" aria-label="지도에 표시할 배분 알고리즘" className="flex flex-wrap gap-2">
          {STRATEGIES.map((item) => (
            <button
              key={item.name}
              type="button"
              aria-pressed={request.strategy === item.name}
              onClick={() => onStrategyChange(item.name)}
              className="min-h-9 cursor-pointer border-2 border-border px-3 text-sm transition-colors hover:border-violet-400 focus-visible:outline-2 focus-visible:outline-ring aria-pressed:border-violet-400 aria-pressed:bg-violet-400/15 aria-pressed:font-semibold"
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {loaded?.error && !pending && (
        <div role="alert" className="flex flex-wrap items-center gap-3 border-2 border-destructive/60 p-3 text-sm text-destructive">
          <CircleAlert aria-hidden="true" className="size-4 shrink-0" />
          지도를 불러오지 못했습니다. ({loaded.error})
          <Button type="button" variant="outline" size="sm" className="rounded-none" onClick={() => setReload((value) => value + 1)}>
            <RotateCw aria-hidden="true" />
            다시 시도
          </Button>
        </div>
      )}

      <figure className={`relative overflow-hidden ${PIXEL_PANEL}`}>
        {map && active ? (
          <iframe
            // Folium 이 만든 독립 HTML 을 sandbox(스크립트만 허용, 사이트와 다른 출처)로 격리해 표시합니다.
            srcDoc={map.html}
            sandbox="allow-scripts"
            title={`${strategyLabel(map.strategy)} 배분 결과 서울시 자치구 단계구분도`}
            className={`block h-[420px] w-full border-0 transition-opacity sm:h-[560px] ${pending ? "opacity-50" : ""}`}
          />
        ) : (
          <div className="grid h-[420px] place-content-center text-sm text-muted-foreground sm:h-[560px]">
            {!loaded?.error && "지도를 그리는 중입니다…"}
          </div>
        )}
        {pending && map && (
          <p role="status" className="absolute top-3 left-1/2 -translate-x-1/2 border-2 border-foreground/70 bg-card px-3 py-1 text-xs">
            {strategyLabel(request.strategy)} 배분으로 지도를 다시 그리는 중…
          </p>
        )}
        {pending && !map && (
          <p role="status" className="sr-only">지도를 불러오는 중입니다.</p>
        )}
        {map && (
          <figcaption className="grid gap-1 border-t-2 border-foreground/80 p-3 text-xs text-muted-foreground sm:flex sm:flex-wrap sm:justify-between">
            <span>
              <span className="font-semibold text-foreground">{strategyLabel(map.strategy)}</span> · 배분 총합 {formatNumber(map.total_allocated)}대 ·
              자치구 {map.district_count}개 · 최대 {map.max_allocated}대 · 색이 진할수록 많이 배분
            </span>
            <span>자치구에 마우스를 올리거나 누르면 상세 정보가 보입니다.</span>
            <span className="sm:basis-full">경계: {map.boundary_source} · 배경: © OpenStreetMap contributors</span>
          </figcaption>
        )}
      </figure>
    </div>
  );
}
