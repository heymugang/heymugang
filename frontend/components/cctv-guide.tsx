import { ArrowDown, ArrowRight } from "lucide-react";
import { PIXEL_PANEL } from "@/components/cctv-charts";

// 05·06 단계: 구조 설명(Server Component). 분석 수치는 담지 않습니다.

const FLOW = [
  { title: "Next.js", body: "app/cctv · lib/api.ts" },
  { title: "FastAPI", body: "cctv_controller.py" },
  { title: "Facade", body: "CctvService" },
  { title: "원본 데이터", body: "backend/spokes/seoul/data" },
];

const FOLDERS = [
  { name: "controller", role: "요청 수신·입력 검증·응답 반환", files: "cctv_controller.py" },
  { name: "service", role: "흐름 조율, 전처리, 지표 분석, 알고리즘 실행, 지도 생성", files: "cctv_service.py · analysis_service.py · allocation_service.py · preprocess_service.py · map_service.py" },
  { name: "builder", role: "배분 조건 구성", files: "allocation_builder.py" },
  { name: "strategy", role: "배분 알고리즘 5종", files: "equal · proportional · weighted · greedy · integer_programming" },
  { name: "handler", role: "입력 조건·배분 결과 검증 체인, 원본 읽기", files: "condition · constraint · budget · fairness · cctv_data_handler.py" },
  { name: "model", role: "API 요청·응답 스키마, 자치구 매핑", files: "cctv_model.py · allocation_request.py · allocation_result.py" },
  { name: "data", role: "원본 파일(무변경)·출처·EDA, 자치구 경계 GeoJSON", files: "crime · cctv · pop_in_seoul · seoul_municipalities_geo_simple" },
];

const ENDPOINTS = [
  { method: "GET", path: "/cctv", body: "데이터 진단·전처리 결과" },
  { method: "GET", path: "/cctv/metrics", body: "자치구별 지표·수요 점수" },
  { method: "POST", path: "/cctv", body: "알고리즘별 배분 결과" },
  { method: "POST", path: "/cctv/map", body: "배분 결과 Folium 단계구분도" },
  { method: "POST", path: "/cctv/simulation", body: "09 지도 시뮬레이션(배분 결과 + 지도)" },
];

export function CctvArchitecture() {
  return (
    <div className="grid gap-4">
      <ol aria-label="요청 흐름" className="flex flex-col items-stretch gap-2 md:flex-row md:items-center">
        {FLOW.map((step, index) => (
          <li key={step.title} className="flex flex-col items-center gap-2 md:flex-1 md:flex-row">
            <div className={`w-full p-3 text-center text-sm ${PIXEL_PANEL}`}>
              <p className="font-semibold">{step.title}</p>
              <p className="mt-0.5 text-xs text-muted-foreground">{step.body}</p>
            </div>
            {index < FLOW.length - 1 && (
              <>
                <ArrowDown aria-hidden="true" className="size-4 shrink-0 text-violet-400 md:hidden" />
                <ArrowRight aria-hidden="true" className="hidden size-4 shrink-0 text-violet-400 md:block" />
              </>
            )}
          </li>
        ))}
      </ol>
      <p className="text-xs text-muted-foreground">
        모든 요청은 FastAPI를 거치며, 프론트엔드는 백엔드가 가공한 JSON만 받습니다. 한글 원본 컬럼은 Service 계층에서 영문 snake_case로 바뀝니다.
      </p>

      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <div className={`overflow-x-auto ${PIXEL_PANEL}`}>
          <table className="w-full min-w-[560px] text-left text-sm">
            <caption className="px-3 pt-3 text-left text-sm font-semibold">backend/spokes/seoul 폴더 구조</caption>
            <thead className="text-xs text-muted-foreground">
              <tr className="border-b border-border">
                <th scope="col" className="px-3 py-2 font-medium">폴더</th>
                <th scope="col" className="px-3 py-2 font-medium">책임</th>
                <th scope="col" className="px-3 py-2 font-medium">주요 파일</th>
              </tr>
            </thead>
            <tbody>
              {FOLDERS.map((folder) => (
                <tr key={folder.name} className="border-b border-border last:border-0">
                  <th scope="row" className="px-3 py-2 font-mono text-xs font-semibold">{folder.name}/</th>
                  <td className="px-3 py-2">{folder.role}</td>
                  <td className="px-3 py-2 text-xs text-muted-foreground">{folder.files}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <ul aria-label="API 목록" className={`grid content-start gap-2 p-4 text-sm ${PIXEL_PANEL}`}>
          {ENDPOINTS.map((endpoint) => (
            <li key={`${endpoint.method} ${endpoint.path}`}>
              <p className="font-mono text-xs">
                <span className="mr-2 bg-violet-400/20 px-1.5 py-0.5 font-semibold">{endpoint.method}</span>
                {endpoint.path}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">{endpoint.body}</p>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

const PATTERNS = [
  {
    name: "Facade",
    where: "service/cctv_service.py",
    body: "Router가 부르는 단일 진입점. 전처리 → 지표 분석 → 배분 조건 구성 → 조건 검증 → 알고리즘 실행·검증 → 지도 생성 흐름을 조율합니다.",
  },
  {
    name: "Builder",
    where: "builder/allocation_builder.py",
    body: "계획 연도, 자치구 수요 점수, 신규 설치 목표, 구별 최소·최대, 알고리즘을 단계별로 받아 배분 조건(AllocationPlan)을 만듭니다.",
  },
  {
    name: "Strategy",
    where: "strategy/*_strategy.py",
    body: "5개 알고리즘이 같은 allocate(plan) 계약을 따릅니다. 등록표에서 이름으로 고르며 분기문 없이 교체합니다.",
  },
  {
    name: "Chain of Responsibility",
    where: "handler/*_handler.py",
    body: "배분 전에는 입력 조건(계획 연도·최소 ≤ 최대·총 대수 범위)을, 배분 후에는 제약조건(25개 구·정수·최소·최대) → 예산(총합) → 공정성(수요 순서)을 검증합니다.",
  },
];

// 03 Geocoding API 실습(선택): 이번 과제 범위에서 구현하지 않은 선택 실습입니다.
export function CctvGeocodingPending() {
  return (
    <div className={`grid gap-2 p-6 text-sm ${PIXEL_PANEL}`}>
      <p className="flex flex-wrap items-center gap-2 font-semibold">
        Geocoding API 실습
        <span className="border-2 border-amber-400 px-1.5 py-0.5 text-xs text-amber-600 dark:text-amber-300">선택 실습 · 미구현</span>
      </p>
      <p className="text-muted-foreground">
        주소를 위도·경도로 바꾸는 Geocoding API 실습은 선택 과제로, 이번 프로젝트에서는 구현하지 않았습니다. 자치구 위치는 KOSTAT 자치구 경계
        데이터(09 Folium 지도 시각화)로 표시합니다.
      </p>
    </div>
  );
}

export function CctvPatterns() {
  return (
    <ul className="grid gap-3 sm:grid-cols-2">
      {PATTERNS.map((pattern, index) => (
        <li key={pattern.name} className={`grid content-start gap-1.5 p-4 text-sm ${PIXEL_PANEL}`}>
          <p className="flex items-center gap-2 font-semibold">
            <span aria-hidden="true" className="grid size-6 place-content-center bg-violet-400 text-xs text-white tabular-nums">
              {index + 1}
            </span>
            {pattern.name}
          </p>
          <p className="font-mono text-xs text-muted-foreground">{pattern.where}</p>
          <p className="text-sm">{pattern.body}</p>
        </li>
      ))}
    </ul>
  );
}
