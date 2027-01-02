import type { SajuChartResponse, SajuPillarDetail, SajuPillarKey } from "@/lib/saju-chart-types";
import { ELEMENT_HANJA, ELEMENT_NAMES, PILLAR_LABELS, elementLabel } from "@/lib/saju-labels";
import { GOLD_TEXT, INK_TEXT, LAVENDER_TEXT, MUTED_TEXT, SERIF, elementStyle } from "@/lib/saju-theme";
import { FramedSection } from "./saju-ornaments";
import { KnotIcon } from "./saju-scenery";

// 레퍼런스 배치: 왼쪽부터 년주·월주·일주·시주
const DISPLAY_ORDER: SajuPillarKey[] = ["year", "month", "day", "hour"];

export function SajuPillarBoard({ chart }: { chart: SajuChartResponse }) {
  const byKey = new Map(chart.pillars.map((detail) => [detail.key, detail]));
  return (
    <FramedSection
      id="saju-pillars-title"
      icon={<KnotIcon />}
      title="나의 사주팔자"
      description="태어난 순간의 하늘과 땅의 기운으로 이루어진 여덟 글자예요. 칸의 색은 오행을 나타내요."
      aside={<ElementLegend />}
    >
      <div className="grid grid-cols-4 gap-2 sm:gap-4">
        {DISPLAY_ORDER.map((key) => (
          <PillarColumn key={key} pillarKey={key} detail={byKey.get(key)} />
        ))}
      </div>
      {!chart.hour_known && (
        <p className={`mt-4 text-sm break-keep ${GOLD_TEXT}`}>태어난 시간을 몰라 시주는 비워 두었어요. 시주는 임의로 만들지 않아요.</p>
      )}
    </FramedSection>
  );
}

function PillarColumn({ pillarKey, detail }: { pillarKey: SajuPillarKey; detail: SajuPillarDetail | undefined }) {
  const isDay = pillarKey === "day";
  return (
    <div className="flex flex-col items-center">
      {/* 레퍼런스의 아이보리 이름표 */}
      <span
        className={`${SERIF} relative z-10 -mb-3 rounded-[4px] border px-3 py-1 text-xs font-semibold sm:px-5 sm:text-sm ${
          isDay ? "border-[#e3c272] bg-[#f3dfa6] text-[#2a1f3d]" : "border-[#d9b45a]/70 bg-[#f7efdc] text-[#2a1f3d]"
        }`}
      >
        {PILLAR_LABELS[pillarKey]}
      </span>
      <div
        className={`flex w-full flex-col items-center gap-2 rounded-[6px] border px-1.5 pt-6 pb-3 sm:gap-3 sm:px-3 ${
          isDay
            ? "border-[#e3c272]/80 bg-[#e3c272]/[0.08] shadow-[0_0_30px_-8px_rgba(227,194,114,0.6)]"
            : "border-[#d9b45a]/30 bg-[#15102a]/70"
        }`}
      >
        {detail ? <FilledPillar detail={detail} isDay={isDay} /> : <EmptyPillar />}
      </div>
    </div>
  );
}

function CharacterTile({ hanja, element, label }: { hanja: string; element: string; label: string }) {
  return (
    <span
      className={`${SERIF} flex aspect-square w-full max-w-[5.5rem] items-center justify-center rounded-[5px] border text-4xl font-bold shadow-[inset_0_1px_0_rgba(255,255,255,0.35),0_6px_14px_-8px_rgba(0,0,0,0.8)] sm:text-6xl ${INK_TEXT} ${elementStyle(element).tile}`}
      aria-label={label}
    >
      {hanja}
    </span>
  );
}

function FilledPillar({ detail, isDay }: { detail: SajuPillarDetail; isDay: boolean }) {
  const pillar = detail.pillar;
  return (
    <>
      <span className={`text-[11px] sm:text-xs ${isDay ? GOLD_TEXT : LAVENDER_TEXT}`}>{detail.stem_ten_god?.name ?? "나 (일간)"}</span>
      <CharacterTile hanja={pillar.stem_hanja} element={pillar.stem_element} label={`천간 ${pillar.stem}, ${elementLabel(pillar.stem_element)}`} />
      <CharacterTile hanja={pillar.branch_hanja} element={pillar.branch_element} label={`지지 ${pillar.branch}, ${elementLabel(pillar.branch_element)}`} />
      <span className={`text-[11px] sm:text-xs ${LAVENDER_TEXT}`}>{detail.branch_ten_god.name}</span>
      <span className={`text-[10px] sm:text-[11px] ${MUTED_TEXT}`}>
        {pillar.stem}
        {pillar.branch} · {ELEMENT_NAMES[pillar.stem_element]}
        {ELEMENT_NAMES[pillar.branch_element]}
      </span>
    </>
  );
}

function EmptyPillar() {
  // 출생 시간 미상: 시주를 만들지 않고 빈칸으로 둡니다.
  const tile = `${SERIF} flex aspect-square w-full max-w-[5.5rem] items-center justify-center rounded-[5px] border border-dashed border-[#c9b6ef]/30 text-3xl text-[#c9b6ef]/35 sm:text-5xl`;
  return (
    <>
      <span className={`text-[11px] sm:text-xs ${MUTED_TEXT}`}>미상</span>
      <span className={tile} aria-hidden="true">
        ?
      </span>
      <span className={tile} aria-hidden="true">
        ?
      </span>
      <span className={`text-center text-[10px] leading-snug break-keep sm:text-[11px] ${MUTED_TEXT}`}>태어난 시간을 몰라 비워 두었어요</span>
    </>
  );
}

function ElementLegend() {
  return (
    <ul className="flex flex-wrap gap-x-3 gap-y-1.5 text-xs" aria-label="오행 색 안내">
      {Object.keys(ELEMENT_HANJA).map((element) => (
        <li key={element} className={`flex items-center gap-1.5 ${elementStyle(element).text}`}>
          <span aria-hidden="true" className={`size-2.5 rounded-[2px] ${elementStyle(element).bar}`} />
          {elementLabel(element)}
        </li>
      ))}
    </ul>
  );
}
