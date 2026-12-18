import { ExternalLink } from "lucide-react";
import { BarList, ChartFigure, PIXEL_PANEL } from "@/components/cctv-charts";
import { CRIME_TYPE_LABELS, SOURCE_LABELS, formatNumber, type CctvSummary } from "@/lib/cctv-types";

const SMPA_STATION_URL = "https://www.smpa.go.kr/user/nd43063.do";
const CRIME_COLUMNS = [
  { type: "murder", key: "murder_count" },
  { type: "robbery", key: "robbery_count" },
  { type: "sexual_assault", key: "sexual_assault_count" },
  { type: "theft", key: "theft_count" },
  { type: "violence", key: "violence_count" },
] as const;

// 01 데이터 수집: GET /cctv 의 sources 와 합계
export function CctvCollection({ summary }: { summary: CctvSummary }) {
  const totals = [
    { label: "자치구", value: `${summary.district_count}개` },
    { label: "CCTV (2026.6 누적)", value: `${formatNumber(summary.cctv_total)}대` },
    { label: "5대 범죄 발생 (2025)", value: `${formatNumber(summary.crime_total)}건` },
    { label: "주민등록 인구 (2025)", value: `${formatNumber(summary.population_total)}명` },
  ];
  return (
    <div className="grid gap-4">
      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {totals.map(({ label, value }) => (
          <div key={label} className={`p-3 ${PIXEL_PANEL}`}>
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="mt-1 text-lg font-bold tabular-nums sm:text-xl">{value}</dd>
          </div>
        ))}
      </dl>
      <ul className="grid gap-3 md:grid-cols-3">
        {summary.sources.map((source) => (
          <li key={source.source} className={`grid content-start gap-2 p-4 text-sm ${PIXEL_PANEL}`}>
            <p className="font-semibold">{SOURCE_LABELS[source.source]}</p>
            <dl className="grid grid-cols-[4.5rem_1fr] gap-x-2 gap-y-1 text-xs">
              <dt className="text-muted-foreground">파일</dt>
              <dd className="break-all">{source.file_name}</dd>
              <dt className="text-muted-foreground">기준일</dt>
              <dd className="tabular-nums">{source.reference_date}</dd>
              <dt className="text-muted-foreground">원본 행</dt>
              <dd className="tabular-nums">{formatNumber(source.raw_row_count)}행</dd>
            </dl>
            <a
              href={source.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 self-start text-xs font-semibold underline underline-offset-4"
            >
              출처 보기
              <ExternalLink aria-hidden="true" className="size-3.5" />
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}

// 02 데이터 탐색: 자치구별 원천 값
export function CctvExploration({ summary }: { summary: CctvSummary }) {
  const byCctv = [...summary.districts].sort((a, b) => b.cctv_count - a.cctv_count);
  const byCrime = [...summary.districts].sort((a, b) => b.crime_count - a.crime_count);
  return (
    <div className="grid gap-4">
      <div className="grid gap-4 lg:grid-cols-2">
        <ChartFigure title="자치구별 CCTV 누적 설치 대수" description="2026년 6월 30일 기준 · 범죄예방 수사용(통합관제센터 연계)">
          <BarList
            label="자치구별 CCTV 대수"
            items={byCctv.map((item) => ({ label: item.district, value: item.cctv_count, display: formatNumber(item.cctv_count) }))}
          />
        </ChartFigure>
        <ChartFigure title="자치구별 5대 범죄 발생 건수" description="2025년 · 경찰서 소재지 기준으로 자치구에 합산">
          <BarList
            label="자치구별 범죄 발생 건수"
            items={byCrime.map((item) => ({ label: item.district, value: item.crime_count, display: formatNumber(item.crime_count) }))}
          />
        </ChartFigure>
      </div>

      <div className={`overflow-x-auto ${PIXEL_PANEL}`}>
        <table className="w-full min-w-[860px] text-left text-sm">
          <caption className="px-3 pt-3 text-left text-sm font-semibold">자치구별 원천 데이터 (25개 구)</caption>
          <thead className="text-xs text-muted-foreground">
            <tr className="border-b border-border">
              <th scope="col" className="px-3 py-2 font-medium">자치구</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">인구</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">CCTV</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">발생</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">검거</th>
              {CRIME_COLUMNS.map(({ type }) => (
                <th key={type} scope="col" className="px-3 py-2 text-right font-medium">
                  {CRIME_TYPE_LABELS[type]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {summary.districts.map((item) => (
              <tr key={item.district} className="border-b border-border last:border-0">
                <th scope="row" className="px-3 py-2 font-medium">{item.district}</th>
                <td className="px-3 py-2 text-right tabular-nums">{formatNumber(item.population)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{formatNumber(item.cctv_count)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{formatNumber(item.crime_count)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{formatNumber(item.arrest_count)}</td>
                {CRIME_COLUMNS.map(({ key }) => (
                  <td key={key} className="px-3 py-2 text-right tabular-nums">
                    {formatNumber(item[key])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

const PREPROCESS_STEPS = [
  { title: "CCTV", body: "엑셀 제목·단위 행과 합계·주석 행을 빼고 자치구 25행만 사용, 2026년 6월 누적 대수 선택" },
  { title: "범죄", body: "‘강간’·‘강간,추행’ 표기를 하나로 통합하고 발생·검거를 나눈 뒤, 경찰서 31곳을 소재지 자치구 25곳으로 합산" },
  { title: "인구", body: "2025년 자치구 합계 행만 사용 (서울 전체 합계 행과 동별 상세 행 제외)" },
  { title: "병합·검증", body: "자치구 기준 1:1 병합 후 25행·결측 0·중복 0을 확인하고, 한글 컬럼을 영문 snake_case로 변환" },
];

// 03 전처리: 진단 결과(sources)와 경찰서 매핑(police_stations)
export function CctvPreprocessing({ summary }: { summary: CctvSummary }) {
  const multiStation = summary.districts.filter((item) => item.police_stations.length > 1);
  return (
    <div className="grid gap-4">
      <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {PREPROCESS_STEPS.map((step, index) => (
          <li key={step.title} className={`p-4 text-sm ${PIXEL_PANEL}`}>
            <p className="font-semibold">
              <span className="mr-1.5 text-violet-500 tabular-nums dark:text-violet-300">{index + 1}</span>
              {step.title}
            </p>
            <p className="mt-1.5 text-xs text-muted-foreground">{step.body}</p>
          </li>
        ))}
      </ol>

      <div className={`overflow-x-auto ${PIXEL_PANEL}`}>
        <table className="w-full min-w-[560px] text-left text-sm">
          <caption className="px-3 pt-3 text-left text-sm font-semibold">원본별 진단 결과</caption>
          <thead className="text-xs text-muted-foreground">
            <tr className="border-b border-border">
              <th scope="col" className="px-3 py-2 font-medium">원본</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">원본 행</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">사용 행</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">결측</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">중복</th>
            </tr>
          </thead>
          <tbody>
            {summary.sources.map((source) => (
              <tr key={source.source} className="border-b border-border last:border-0">
                <th scope="row" className="px-3 py-2 font-medium">{SOURCE_LABELS[source.source]}</th>
                <td className="px-3 py-2 text-right tabular-nums">{formatNumber(source.raw_row_count)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{formatNumber(source.used_row_count)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{formatNumber(source.missing_count)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{formatNumber(source.duplicate_count)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <section aria-labelledby="cctv-station-mapping" className={`p-4 ${PIXEL_PANEL}`}>
        <h3 id="cctv-station-mapping" className="font-semibold">경찰서 → 자치구 매핑</h3>
        <p className="mt-1 text-xs text-muted-foreground">
          경찰서 소재지 기준입니다. 경찰서가 2곳인 자치구는 {multiStation.length}곳이며, 실제 관할구역 경계와는 일부 다를 수 있습니다.{" "}
          <a href={SMPA_STATION_URL} target="_blank" rel="noopener noreferrer" className="underline underline-offset-4">
            서울경찰청 경찰서 주소
          </a>
        </p>
        <ul className="mt-3 grid grid-cols-2 gap-1.5 text-xs sm:grid-cols-3 lg:grid-cols-5">
          {summary.districts.map((item) => (
            <li
              key={item.district}
              className={`flex justify-between gap-2 border px-2 py-1.5 ${
                item.police_stations.length > 1 ? "border-pink-400 bg-pink-400/10" : "border-border"
              }`}
            >
              <span className="font-medium">{item.district}</span>
              <span className="text-muted-foreground">{item.police_stations.join("·")}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
