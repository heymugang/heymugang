"use client";

import { useEffect, useState, type ReactNode } from "react";
import { Cctv, ExternalLink, Menu, RotateCw, X } from "lucide-react";
import { CctvAllocation } from "@/components/cctv-allocation";
import { PIXEL_PANEL } from "@/components/cctv-charts";
import { CctvCollection, CctvExploration, CctvPreprocessing } from "@/components/cctv-data";
import { CctvMap } from "@/components/cctv-map";
import { CctvMetricsSection } from "@/components/cctv-metrics";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import {
  DEFAULT_ALLOCATION_REQUEST,
  SOURCE_LABELS,
  type AllocationRequest,
  type CctvMetrics,
  type CctvSummary,
} from "@/lib/cctv-types";
import { pixelFont } from "@/lib/pixel-font";

const STEPS = [
  { number: "01", title: "데이터 수집", id: "collection" },
  { number: "02", title: "데이터 탐색", id: "exploration" },
  { number: "03", title: "Geocoding API 실습 (선택)", id: "geocoding" },
  { number: "04", title: "데이터 진단 및 전처리", id: "preprocessing" },
  { number: "05", title: "자치구별 지표 비교", id: "metrics" },
  { number: "06", title: "프로젝트 아키텍처", id: "architecture" },
  { number: "07", title: "추천 디자인 패턴", id: "patterns" },
  { number: "08", title: "Strategy 패턴에 추가할 최적화 알고리즘", id: "optimization" },
  { number: "09", title: "Folium 지도 시각화", id: "map" },
] as const;
type StepId = (typeof STEPS)[number]["id"];

const CONTENTS = [
  { title: "데이터 준비", steps: STEPS.slice(0, 4) },
  { title: "데이터 분석 및 설계", steps: STEPS.slice(4, 7) },
  { title: "최적화 및 시각화", steps: STEPS.slice(7) },
];

type Resource<T> = { data: T | null; error: string | null; reload: () => void };

function useResource<T>(path: string): Resource<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let active = true;
    api<T>(path)
      .then((payload) => {
        if (active) setData(payload);
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "데이터를 불러오지 못했습니다.");
      });
    return () => {
      active = false;
    };
  }, [path, version]);

  return {
    data,
    error,
    reload: () => {
      setError(null);
      setVersion((value) => value + 1);
    },
  };
}

function ResourceView<T>({ resource, label, children }: { resource: Resource<T>; label: string; children: (data: T) => ReactNode }) {
  if (resource.error) {
    return (
      <div role="alert" className={`grid justify-items-center gap-3 p-6 text-center text-sm ${PIXEL_PANEL}`}>
        <p className="text-destructive">{label}을(를) 불러오지 못했습니다. ({resource.error})</p>
        <Button type="button" variant="outline" className="rounded-none" onClick={resource.reload}>
          <RotateCw aria-hidden="true" />
          다시 시도
        </Button>
      </div>
    );
  }
  if (!resource.data) {
    return (
      <div role="status" className={`grid justify-items-center gap-3 p-8 text-sm text-muted-foreground ${PIXEL_PANEL}`}>
        <span aria-hidden="true" className="flex gap-1.5">
          {[0, 1, 2].map((index) => (
            <span key={index} className="size-2.5 animate-pulse bg-violet-400" style={{ animationDelay: `${index * 200}ms` }} />
          ))}
        </span>
        {label}을(를) 불러오는 중입니다…
      </div>
    );
  }
  return <>{children(resource.data)}</>;
}

type CctvContentProps = {
  geocoding: ReactNode;
  architecture: ReactNode;
  patterns: ReactNode;
};

export function CctvContent({ geocoding, architecture, patterns }: CctvContentProps) {
  const summary = useResource<CctvSummary>("/cctv");
  const metrics = useResource<CctvMetrics>("/cctv/metrics");
  const [current, setCurrent] = useState<StepId>("collection");
  const [contentsOpen, setContentsOpen] = useState(false);
  // 배분 계산·지도는 07·08 단계를 처음 열 때 요청하고, 이후에는 입력과 결과를 유지합니다.
  const [optimizationVisited, setOptimizationVisited] = useState(false);
  const [mapVisited, setMapVisited] = useState(false);
  // 08 최적화 알고리즘과 09 지도 시뮬레이션이 함께 쓰는 배분 조건. 한쪽에서 실행에 성공하면
  // 다른 쪽을 그 조건으로 다시 마운트해(key 변경) 두 화면의 결과를 맞춥니다.
  const [appliedRequest, setAppliedRequest] = useState<AllocationRequest>(DEFAULT_ALLOCATION_REQUEST);
  const [appliedMetrics, setAppliedMetrics] = useState<CctvMetrics | null>(null);
  const [allocationVersion, setAllocationVersion] = useState(0);
  const [mapVersion, setMapVersion] = useState(0);
  const step = STEPS.find((item) => item.id === current) ?? STEPS[0];
  const ContentsIcon = contentsOpen ? X : Menu;

  function select(id: StepId) {
    setCurrent(id);
    setContentsOpen(false);
    if (id === "optimization") setOptimizationVisited(true);
    if (id === "map") setMapVisited(true);
  }

  function applyMetrics(result: CctvMetrics) {
    setAppliedMetrics(result);
    setAppliedRequest((prev) => ({ ...prev, weights: result.weights }));
    setAllocationVersion((value) => value + 1);
    setMapVersion((value) => value + 1);
  }

  function applyFromAllocation(request: AllocationRequest) {
    setAppliedRequest(request);
    setMapVersion((value) => value + 1);
  }

  function applyFromMap(request: AllocationRequest) {
    setAppliedRequest(request);
    setAllocationVersion((value) => value + 1);
  }

  return (
    <section aria-labelledby="cctv-project-title" className="mt-6 w-full text-foreground sm:mt-8">
      <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 border-b-2 border-foreground/80 pb-4">
        <div className="flex min-w-0 items-center gap-3">
          <span aria-hidden="true" className="grid size-10 shrink-0 place-content-center bg-violet-400 text-white shadow-[3px_3px_0_0_oklch(0.72_0.17_350)]">
            <Cctv className="size-5" />
          </span>
          <div className="min-w-0">
            <h1 id="cctv-project-title" className="text-lg font-bold sm:text-xl">서울시 CCTV 1,000대 추가 배분 추천</h1>
            <p className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
              <span className={`${pixelFont.className} text-[10px] tracking-tight text-violet-500 dark:text-violet-300`}>SEOUL CCTV OPTIMIZER</span>
              <span>실습 프로젝트 02 · 최적화</span>
            </p>
          </div>
        </div>
        <Button
          type="button"
          variant="outline"
          aria-expanded={contentsOpen}
          aria-controls="cctv-contents"
          onClick={() => setContentsOpen(!contentsOpen)}
          className="ml-auto rounded-none border-2 border-foreground/80 shadow-[3px_3px_0_0_oklch(0.7_0.15_295/0.7)]"
        >
          <ContentsIcon aria-hidden="true" />
          {contentsOpen ? "목차 닫기" : "목차 보기"}
        </Button>
      </header>

      <nav id="cctv-contents" aria-label="CCTV 프로젝트 목차" hidden={!contentsOpen} className={`mt-4 p-3 sm:p-4 ${PIXEL_PANEL}`}>
        <div className="grid gap-4 sm:grid-cols-3">
          {CONTENTS.map(({ title, steps }) => (
            <div key={title}>
              <p className="mb-2 px-2 text-sm font-semibold">{title}</p>
              <ol>
                {steps.map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      aria-current={current === item.id ? "step" : undefined}
                      aria-controls={`cctv-step-${item.id}`}
                      onClick={() => select(item.id)}
                      className="flex min-h-10 w-full cursor-pointer items-center gap-3 px-2 text-left text-sm text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring aria-[current=step]:bg-violet-400/15 aria-[current=step]:font-semibold aria-[current=step]:text-foreground"
                    >
                      <span className={`${pixelFont.className} text-[9px] text-violet-500 dark:text-violet-300`}>{item.number}</span>
                      {item.title}
                    </button>
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </div>
      </nav>

      <h2 className="mt-6 mb-3 flex items-center gap-2 text-base font-bold">
        <span className={`${pixelFont.className} text-xs text-violet-500 dark:text-violet-300`}>{step.number}</span>
        {step.title}
      </h2>

      {/* 단계를 오가도 입력·선택 상태가 유지되도록 hidden 으로만 전환합니다. */}
      <div id="cctv-step-collection" hidden={current !== "collection"}>
        <ResourceView resource={summary} label="데이터 수집 결과">{(data) => <CctvCollection summary={data} />}</ResourceView>
      </div>
      <div id="cctv-step-exploration" hidden={current !== "exploration"}>
        <ResourceView resource={summary} label="데이터 탐색 결과">{(data) => <CctvExploration summary={data} />}</ResourceView>
      </div>
      <div id="cctv-step-geocoding" hidden={current !== "geocoding"}>
        {geocoding}
      </div>
      <div id="cctv-step-preprocessing" hidden={current !== "preprocessing"}>
        <ResourceView resource={summary} label="전처리 결과">{(data) => <CctvPreprocessing summary={data} />}</ResourceView>
      </div>
      <div id="cctv-step-metrics" hidden={current !== "metrics"}>
        <ResourceView resource={metrics} label="자치구별 지표">{(data) => <CctvMetricsSection metrics={appliedMetrics ?? data} onApplied={applyMetrics} />}</ResourceView>
      </div>
      <div id="cctv-step-architecture" hidden={current !== "architecture"}>
        {architecture}
      </div>
      <div id="cctv-step-patterns" hidden={current !== "patterns"}>
        {patterns}
      </div>
      <div id="cctv-step-optimization" hidden={current !== "optimization"}>
        {optimizationVisited && (
          <CctvAllocation key={allocationVersion} initialRequest={appliedRequest} onApplied={applyFromAllocation} />
        )}
      </div>
      <div id="cctv-step-map" hidden={current !== "map"}>
        {mapVisited && (
          <CctvMap key={mapVersion} initialRequest={appliedRequest} active={current === "map"} onApplied={applyFromMap} />
        )}
      </div>

      <footer aria-labelledby="cctv-sources-title" className={`mt-8 grid gap-4 p-4 text-sm md:grid-cols-2 ${PIXEL_PANEL}`}>
        <div>
          <h2 id="cctv-sources-title" className="font-semibold">데이터 출처 · 기준일</h2>
          {summary.data ? (
            <ul className="mt-2 space-y-1.5 text-xs">
              {summary.data.sources.map((source) => (
                <li key={source.source} className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                  <span className="font-medium">{SOURCE_LABELS[source.source]}</span>
                  <span className="text-muted-foreground tabular-nums">기준일 {source.reference_date}</span>
                  <a
                    href={source.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-0.5 underline underline-offset-4"
                  >
                    출처
                    <ExternalLink aria-hidden="true" className="size-3" />
                  </a>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-xs text-muted-foreground">{summary.error ? "출처 정보를 불러오지 못했습니다." : "불러오는 중…"}</p>
          )}
        </div>
        <div>
          <h2 className="font-semibold">분석 한계</h2>
          {metrics.data ? (
            <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-muted-foreground">
              {metrics.data.limitations.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-xs text-muted-foreground">{metrics.error ? "분석 한계를 불러오지 못했습니다." : "불러오는 중…"}</p>
          )}
        </div>
      </footer>
    </section>
  );
}
