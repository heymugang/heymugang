import type { ReactNode } from "react";
import { SpritePixels } from "@/components/pixel-sprite";
import type { AgentId } from "@/lib/office-types";

// 별빛 연구소 픽셀 장면. 래스터 이미지 없이 SVG 사각형으로 그립니다(좌표 단위 = 1픽셀).
const W = 384;
const H = 128;
const FLOOR_Y = 92;

const C = {
  outline: "#1d1626",
  wallTop: "#2a2046",
  wallBottom: "#3a2a52",
  wood: "#7a4d2b",
  woodDark: "#55331c",
  woodLight: "#9a653a",
  floor: "#5c3b26",
  floorLine: "#4a2e1d",
  skyTop: "#151a45",
  skyBottom: "#2d2a6e",
  star: "#fff4c2",
  moon: "#ffe08a",
  leaf: "#5f9a4c",
  leafDark: "#3f7236",
  pot: "#b8643a",
  lamp: "#ffd27a",
  rug: "#4b2f6e",
  rugBorder: "#7c4dbd",
  sofa: "#7a4589",
  sofaDark: "#5c3268",
  screen: "#8fd3ff",
  screenAlt: "#c3a6ff",
};

const BOOK_COLORS = ["#c25b5b", "#e0a84f", "#5b86c2", "#7fae6a", "#a67ce0", "#d98aa8", "#e6d3a3"];

const STARS: [number, number][] = [
  [124, 14], [131, 30], [140, 20], [148, 40], [127, 48], [152, 26],
  [168, 34], [175, 44], [186, 14], [194, 38], [171, 52], [196, 22],
  [212, 18], [220, 36], [229, 24], [238, 44], [216, 50], [236, 12],
  [58, 6], [92, 10], [276, 8], [318, 12], [104, 4], [300, 4],
];

const MOON = ["..yyyy..", ".yyyy...", "yyyy....", "yyy.....", "yyy.....", "yyyy....", ".yyyy...", "..yyyy.."];

function Rect(props: { x: number; y: number; w: number; h: number; fill: string; className?: string; opacity?: number }) {
  return (
    <rect
      x={props.x}
      y={props.y}
      width={props.w}
      height={props.h}
      fill={props.fill}
      opacity={props.opacity}
      className={props.className}
    />
  );
}

function ArchWindow({ x, children }: { x: number; children?: ReactNode }) {
  const w = 38;
  const top = 6;
  const bottom = 66;
  return (
    <g>
      {/* 아치형 창틀 */}
      <Rect x={x + 6} y={top} w={w - 12} h={2} fill={C.wood} />
      <Rect x={x + 3} y={top + 2} w={w - 6} h={2} fill={C.wood} />
      <Rect x={x + 1} y={top + 4} w={w - 2} h={2} fill={C.wood} />
      <Rect x={x} y={top + 6} w={w} h={bottom - top - 6} fill={C.wood} />
      {/* 밤하늘 */}
      <Rect x={x + 7} y={top + 2} w={w - 14} h={2} fill={C.skyTop} />
      <Rect x={x + 4} y={top + 4} w={w - 8} h={2} fill={C.skyTop} />
      <Rect x={x + 2} y={top + 6} w={w - 4} h={24} fill={C.skyTop} />
      <Rect x={x + 2} y={top + 30} w={w - 4} h={bottom - top - 32} fill={C.skyBottom} />
      {children}
      {/* 창살 */}
      <Rect x={x + w / 2 - 1} y={top + 2} w={2} h={bottom - top - 2} fill={C.wood} />
      <Rect x={x + 2} y={top + 30} w={w - 4} h={2} fill={C.wood} />
      <Rect x={x - 2} y={bottom} w={w + 4} h={3} fill={C.woodLight} />
    </g>
  );
}

function Bookshelf({ x }: { x: number }) {
  const w = 32;
  return (
    <g>
      <Rect x={x} y={16} w={w} h={FLOOR_Y - 16} fill={C.woodDark} />
      <Rect x={x + 2} y={18} w={w - 4} h={FLOOR_Y - 20} fill="#3a2418" />
      {[0, 1, 2, 3].map((shelf) => {
        const baseY = 32 + shelf * 16;
        let cursor = x + 3;
        const books: ReactNode[] = [];
        let i = 0;
        while (cursor < x + w - 5) {
          const bw = 2 + ((i + shelf + x) % 2);
          const bh = 9 + ((i * 3 + shelf + x) % 4);
          books.push(
            <Rect
              key={i}
              x={cursor}
              y={baseY - bh}
              w={bw}
              h={bh}
              fill={BOOK_COLORS[(i * 2 + shelf + x) % BOOK_COLORS.length]}
            />,
          );
          cursor += bw + ((i + shelf) % 5 === 4 ? 2 : 0);
          i += 1;
        }
        return (
          <g key={shelf}>
            {books}
            <Rect x={x + 1} y={baseY} w={w - 2} h={2} fill={C.wood} />
          </g>
        );
      })}
    </g>
  );
}

function Plant({ x, y, size = 1 }: { x: number; y: number; size?: number }) {
  const s = size;
  return (
    <g>
      <Rect x={x + 2 * s} y={y} w={3 * s} h={4 * s} fill={C.leafDark} />
      <Rect x={x} y={y + 2 * s} w={3 * s} h={3 * s} fill={C.leaf} />
      <Rect x={x + 5 * s} y={y + 1 * s} w={3 * s} h={4 * s} fill={C.leaf} />
      <Rect x={x + 3 * s} y={y - 2 * s} w={2 * s} h={3 * s} fill={C.leaf} />
      <Rect x={x + 1 * s} y={y + 5 * s} w={6 * s} h={5 * s} fill={C.pot} />
      <Rect x={x + 1 * s} y={y + 5 * s} w={6 * s} h={1 * s} fill="#8f4a28" />
    </g>
  );
}

function Vine({ x, length }: { x: number; length: number }) {
  return (
    <g>
      <Rect x={x} y={0} w={1} h={length} fill={C.leafDark} />
      {Array.from({ length: Math.floor(length / 4) }, (_, i) => (
        <Rect
          key={i}
          x={i % 2 === 0 ? x - 2 : x + 1}
          y={i * 4 + 2}
          w={2}
          h={2}
          fill={i % 3 === 0 ? C.leafDark : C.leaf}
        />
      ))}
    </g>
  );
}

function Glow({ cx, cy, r }: { cx: number; cy: number; r: number }) {
  return <circle cx={cx} cy={cy} r={r} fill="url(#office-warm-glow)" />;
}

function Desk({ x, agent, screen }: { x: number; agent: AgentId; screen: string }) {
  const top = FLOOR_Y - 4;
  return (
    <g>
      {/* 의자 등받이 */}
      <Rect x={x + 3} y={top - 12} w={18} h={12} fill={C.woodDark} />
      {/* 캐릭터 상반신 */}
      <g transform={`translate(${x + 4} ${top - 14})`}>
        <SpritePixels agent={agent} />
      </g>
      {/* 모니터 */}
      <Rect x={x + 24} y={top - 12} w={14} h={10} fill={C.outline} />
      <Rect x={x + 25} y={top - 11} w={12} h={8} fill={screen} />
      <Rect x={x + 26} y={top - 10} w={6} h={1} fill="#ffffff" opacity={0.7} />
      <Rect x={x + 26} y={top - 8} w={8} h={1} fill="#ffffff" opacity={0.45} />
      <Rect x={x + 30} y={top - 2} w={2} h={2} fill={C.outline} />
      {/* 책상 */}
      <Rect x={x} y={top} w={42} h={3} fill={C.woodLight} />
      <Rect x={x} y={top + 3} w={42} h={1} fill={C.woodDark} />
      <Rect x={x + 2} y={top + 4} w={3} h={14} fill={C.woodDark} />
      <Rect x={x + 37} y={top + 4} w={3} h={14} fill={C.woodDark} />
      {/* 머그컵 */}
      <Rect x={x + 18} y={top - 3} w={3} h={3} fill="#f1ece0" />
    </g>
  );
}

type OfficeSceneProps = {
  /** 만수도령 캐릭터 클릭 시(사주 요청 관리 페이지 이동) */
  onSajuClick?: () => void;
};

export function OfficeScene({ onSajuClick }: OfficeSceneProps) {
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      preserveAspectRatio="xMidYMid slice"
      shapeRendering="crispEdges"
      role="img"
      aria-label="별빛이 보이는 밤하늘 연구소에서 헤이무강 에이전트들이 일하는 픽셀 아트 장면"
      className="block h-full w-full"
    >
      <defs>
        <linearGradient id="office-wall" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={C.wallTop} />
          <stop offset="1" stopColor={C.wallBottom} />
        </linearGradient>
        <radialGradient id="office-warm-glow">
          <stop offset="0" stopColor="#ffcf7a" stopOpacity="0.55" />
          <stop offset="1" stopColor="#ffcf7a" stopOpacity="0" />
        </radialGradient>
      </defs>

      {/* 벽과 바닥 */}
      <Rect x={0} y={0} w={W} h={FLOOR_Y} fill="url(#office-wall)" />
      <Rect x={0} y={FLOOR_Y} w={W} h={H - FLOOR_Y} fill={C.floor} />
      {[98, 105, 113, 121].map((y) => (
        <Rect key={y} x={0} y={y} w={W} h={1} fill={C.floorLine} />
      ))}
      <Rect x={0} y={FLOOR_Y - 2} w={W} h={2} fill={C.woodDark} />

      {/* 벽 위쪽 별빛(천장 틈) */}
      {STARS.filter(([x]) => x < 118 || x > 246).map(([x, y]) => (
        <Rect key={`${x}-${y}`} x={x} y={y} w={1} h={1} fill={C.star} opacity={0.5} />
      ))}

      {/* 창문 3개와 밤하늘 */}
      <ArchWindow x={118}>
        {STARS.filter(([x]) => x >= 118 && x < 156).map(([x, y], i) => (
          <Rect key={`${x}-${y}`} x={x} y={y} w={1} h={1} fill={C.star} className={i % 2 ? "motion-safe:animate-pulse" : undefined} />
        ))}
      </ArchWindow>
      <ArchWindow x={162}>
        {STARS.filter(([x]) => x >= 162 && x < 200).map(([x, y], i) => (
          <Rect key={`${x}-${y}`} x={x} y={y} w={1} h={1} fill={C.star} className={i % 2 ? undefined : "motion-safe:animate-pulse"} />
        ))}
        {MOON.map((row, y) =>
          Array.from(row).map((pixel, x) =>
            pixel === "y" ? <Rect key={`m-${x}-${y}`} x={184 + x} y={14 + y} w={1} h={1} fill={C.moon} /> : null,
          ),
        )}
      </ArchWindow>
      <ArchWindow x={206}>
        {STARS.filter(([x]) => x >= 206 && x < 246).map(([x, y], i) => (
          <Rect key={`${x}-${y}`} x={x} y={y} w={1} h={1} fill={C.star} className={i % 3 === 0 ? "motion-safe:animate-pulse" : undefined} />
        ))}
        {/* 먼 풍차 실루엣 */}
        <Rect x={232} y={52} w={3} h={8} fill="#1a1838" />
        <Rect x={229} y={50} w={9} h={1} fill="#1a1838" />
        <Rect x={233} y={47} w={1} h={7} fill="#1a1838" />
      </ArchWindow>

      {/* 책장 */}
      <Bookshelf x={4} />
      <Bookshelf x={348} />

      {/* 벽 그림과 별자리 포스터 */}
      <Rect x={50} y={22} w={26} h={18} fill={C.wood} />
      <Rect x={52} y={24} w={22} h={14} fill="#3d4f8a" />
      <Rect x={52} y={32} w={22} h={6} fill="#5f8a4c" />
      <Rect x={60} y={28} w={6} h={4} fill="#c7a36b" />
      <Rect x={68} y={26} w={2} h={2} fill={C.moon} />
      <Rect x={296} y={20} w={24} h={22} fill={C.woodDark} />
      <Rect x={298} y={22} w={20} h={18} fill="#1f2152" />
      {[[301, 25], [306, 30], [311, 27], [315, 34], [303, 36]].map(([x, y]) => (
        <Rect key={`p-${x}`} x={x} y={y} w={1} h={1} fill={C.star} />
      ))}

      {/* 벽 조명 */}
      <Glow cx={100} cy={34} r={22} />
      <Glow cx={268} cy={34} r={22} />
      <Rect x={98} y={30} w={5} h={4} fill={C.lamp} />
      <Rect x={99} y={34} w={3} h={2} fill={C.woodDark} />
      <Rect x={266} y={30} w={5} h={4} fill={C.lamp} />
      <Rect x={267} y={34} w={3} h={2} fill={C.woodDark} />

      {/* 천장 덩굴 */}
      <Rect x={36} y={0} w={78} h={2} fill={C.leafDark} />
      <Rect x={250} y={0} w={96} h={2} fill={C.leafDark} />
      <Vine x={40} length={26} />
      <Vine x={84} length={16} />
      <Vine x={110} length={30} />
      <Vine x={254} length={28} />
      <Vine x={290} length={14} />
      <Vine x={340} length={34} />

      {/* 러그 */}
      <Rect x={118} y={108} w={140} h={14} fill={C.rugBorder} />
      <Rect x={120} y={110} w={136} h={10} fill={C.rug} />
      {[130, 150, 170, 190, 210, 230, 246].map((x) => (
        <Rect key={`r-${x}`} x={x} y={114} w={3} h={2} fill={C.rugBorder} />
      ))}

      {/* 책상과 에이전트 */}
      <Desk x={40} agent="manager" screen={C.screenAlt} />
      <Desk x={84} agent="backend" screen={C.screen} />
      <Desk x={166} agent="frontend" screen={C.screen} />
      <Desk x={210} agent="data_analyst" screen={C.screenAlt} />

      {/* 천체망원경과 랜턴 */}
      <g>
        <Rect x={143} y={74} w={2} h={34} fill={C.woodDark} />
        {Array.from({ length: 10 }, (_, i) => (
          <g key={i}>
            <Rect x={142 - i} y={80 + i * 3} w={2} h={3} fill={C.woodDark} />
            <Rect x={144 + i} y={80 + i * 3} w={2} h={3} fill={C.woodDark} />
          </g>
        ))}
        {Array.from({ length: 9 }, (_, i) => (
          <Rect key={`t-${i}`} x={134 + i * 3} y={78 - i * 2} w={4} h={5} fill={i === 2 || i === 6 ? "#7a5226" : "#c08a3e"} />
        ))}
        <Rect x={160} y={58} w={5} h={6} fill="#c08a3e" />
      </g>
      <Glow cx={158} cy={104} r={12} />
      <Rect x={155} y={100} w={6} h={8} fill={C.outline} />
      <Rect x={156} y={102} w={4} h={5} fill={C.lamp} />
      <Rect x={156} y={98} w={4} h={2} fill={C.outline} />

      {/* 소파와 디자이너, 고양이 */}
      <Glow cx={300} cy={74} r={16} />
      <Rect x={256} y={80} w={50} h={12} fill={C.sofaDark} />
      <g transform="translate(264 74)">
        <SpritePixels agent="designer" />
      </g>
      <Rect x={258} y={88} w={46} h={8} fill={C.sofa} />
      <Rect x={252} y={82} w={6} h={16} fill={C.sofaDark} />
      <Rect x={304} y={82} w={6} h={16} fill={C.sofaDark} />
      <Rect x={258} y={96} w={46} h={2} fill={C.sofaDark} />
      {/* 고양이 */}
      <Rect x={284} y={84} w={10} h={4} fill="#e0a05a" />
      <Rect x={292} y={81} w={5} h={5} fill="#e0a05a" />
      <Rect x={292} y={80} w={1} h={1} fill="#e0a05a" />
      <Rect x={296} y={80} w={1} h={1} fill="#e0a05a" />
      <Rect x={293} y={83} w={1} h={1} fill={C.outline} />
      <Rect x={282} y={85} w={2} h={1} fill="#e0a05a" />
      {/* 소파 옆 스탠드 */}
      <Rect x={298} y={66} w={8} h={5} fill={C.lamp} />
      <Rect x={301} y={71} w={2} h={9} fill={C.woodDark} />

      {/* QA 책상 */}
      <Desk x={312} agent="qa" screen={C.screen} />

      {/* 만수 */}
      <g transform="translate(96 100)">
        <SpritePixels agent="ceo_mansu" />
      </g>
      <Rect x={113} y={106} w={7} h={6} fill="#c08a3e" />
      <Rect x={114} y={104} w={5} h={2} fill="#f1ece0" />

      {/* 만수도령: 러그 위 방석에 앉아 소반 위 사주 두루마리를 펼친 모습. 클릭하면 사주 요청 관리로 이동합니다. */}
      {/* 키보드·스크린리더 사용자는 아래 만수도령 카드로 같은 페이지에 이동합니다. */}
      <g onClick={onSajuClick} className={onSajuClick ? "cursor-pointer hover:brightness-125" : undefined}>
        {onSajuClick && <title>만수도령 · 사주 요청 관리</title>}
        <Rect x={196} y={102} w={40} h={20} fill="transparent" />
        <Rect x={198} y={116} w={20} h={4} fill={C.rugBorder} />
        <Rect x={199} y={117} w={18} h={2} fill="#9a6be0" />
        <g transform="translate(200 103)">
          <SpritePixels agent="saju" />
        </g>
        <Rect x={219} y={112} w={16} h={2} fill={C.woodLight} />
        <Rect x={219} y={114} w={16} h={1} fill={C.woodDark} />
        <Rect x={220} y={115} w={2} h={5} fill={C.woodDark} />
        <Rect x={232} y={115} w={2} h={5} fill={C.woodDark} />
        <Rect x={222} y={109} w={10} h={3} fill="#f1ece0" />
        <Rect x={221} y={109} w={1} h={3} fill="#c08a3e" />
        <Rect x={232} y={109} w={1} h={3} fill="#c08a3e" />
        <Rect x={224} y={110} w={1} h={1} fill="#c25b5b" />
        <Rect x={227} y={110} w={1} h={1} fill={C.outline} />
        <Rect x={229} y={110} w={1} h={1} fill="#c25b5b" />
      </g>

      {/* 화분 */}
      <Plant x={34} y={100} />
      <Plant x={240} y={96} size={1} />
      <Plant x={336} y={102} />
    </svg>
  );
}
