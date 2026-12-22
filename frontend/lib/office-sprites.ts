import type { AgentId } from "@/lib/office-types";
import type { CharacterKey } from "@/store/auth-store";

// 16×16 픽셀 상반신 스프라이트. 이미지 파일 없이 문자 격자와 팔레트로 그립니다.
// "." = 투명, 그 밖의 글자 = 팔레트 색. 오버레이의 "." 은 기본 격자를 그대로 둡니다.

export type SpritePalette = Record<string, string>;

export type Sprite = {
  rows: string[];
  palette: SpritePalette;
};

const SIZE = 16;

// 사람 캐릭터 공통 얼굴·몸통 (k 외곽선, s 피부, S 그림자, e 눈, b 볼, m 입, c/C 옷)
const HUMAN_BASE = [
  "................",
  "................",
  "....kkkkkkkk....",
  "...kssssssssk...",
  "..kssssssssssk..",
  "..kssssssssssk..",
  "..kssessssessk..",
  "..kssessssessk..",
  "..ksbssmmssbsk..",
  "..kssssssssssk..",
  "...kssssssssk...",
  "....kkSSSSkk....",
  "..kcccSSSSccck..",
  ".kccccccccccccK.",
  ".kcccCccccCccck.",
  ".kcccCccccCccck.",
];

const BASE_COLORS: SpritePalette = {
  k: "#2a1f3d",
  K: "#2a1f3d",
  s: "#f6d2b8",
  S: "#e0ae92",
  e: "#2a1f3d",
  b: "#f29cae",
  m: "#b5566a",
};

function overlay(base: string[], layer: string[]): string[] {
  return base.map((row, y) => {
    const top = layer[y] ?? "";
    return Array.from(row, (pixel, x) => {
      const value = top[x] ?? ".";
      if (value === ".") return pixel;
      if (value === "x") return ".";
      return value;
    }).join("");
  });
}

function human(layer: string[], colors: SpritePalette): Sprite {
  return { rows: overlay(HUMAN_BASE, layer), palette: { ...BASE_COLORS, ...colors } };
}

const MANAGER = human(
  [
    "...........hh...",
    "....hhhhhhhhhh..",
    "...hhhhhhhhhhh..",
    "..hhahhhhhhhhh..",
    "..hhhhhhhhhhhh..",
    "..hhsssssshhhh..",
    ".hh..........hh.",
    ".hh..........hh.",
    ".hh..........hh.",
    ".hH..........Hh.",
    ".hH..........Hh.",
  ],
  { h: "#a67ce0", H: "#7d55b8", a: "#ffd166", c: "#c9b6f2", C: "#9f86d6" },
);

const BACKEND = human(
  [
    "................",
    "....hh.hhh.h....",
    "...hhhhhhhhhh...",
    "..hhhhhhhhhhhh..",
    "..hhhhhhhhhhhh..",
    "..hhHsshhssHhh..",
    "..h..........h..",
    "..h..........h..",
  ],
  { h: "#6b4226", H: "#4a2c19", c: "#3f6fb5", C: "#2f5590" },
);

const FRONTEND = human(
  [
    "................",
    "....aaaaaaaa....",
    "...aaaaaaaaaa...",
    "...aAAAAAAAAa...",
    ".aaaaaaaaaaaaaa.",
    "..hhhhshhshhhh..",
    "..h..........h..",
    "..h..........h..",
    "..h..........h..",
  ],
  { h: "#f4cf6b", a: "#e9d2a6", A: "#b9875a", c: "#f1ece0", C: "#cfc6b2" },
);

const DATA_ANALYST = human(
  [
    "....aaaaaaaa....",
    "...a.hhhhhh.a...",
    "..ahhhhhhhhhha..",
    ".ahhhhhhhhhhhha.",
    ".ahhhhhhhhhhhha.",
    ".ahhhsshhsshhha.",
    ".aah........haa.",
    ".aah........haa.",
    ".aa..........aa.",
  ],
  { h: "#f08bb4", a: "#5b3f8c", c: "#ffffff", C: "#e6dcf5" },
);

const DESIGNER = human(
  [
    "................",
    ".....hhhhhh.....",
    "...hhhhhhhhhh...",
    "..hhhhhhhhhhhh..",
    "..hhhhhhhhhhhh..",
    "..hhggghhggghh..",
    "..h.g.g..g.g.h..",
    "..h.g.gggg.g.h..",
  ],
  { h: "#3b2a2a", g: "#c9a15a", c: "#c2552f", C: "#9a3f20" },
);

const QA = human(
  [
    ".......aa.......",
    "....aaaaaaaa....",
    "...aaaaaaaaaa...",
    "..aaaaaaaaaaaa..",
    "..AAAAAAAAAAAA..",
    "..hhhsshhsshhh..",
    "..h..........h..",
    "..h..........h..",
  ],
  { h: "#7a4b2a", a: "#7fa05a", A: "#5c7a3f", c: "#d9a441", C: "#b5832b" },
);

// CEO 만수: 하얀 털, 쫑긋한 두 귀, 검은 눈·코, 보라색 목걸이(금색 이름표)
const CEO_MANSU: Sprite = {
  rows: [
    "..kk........kk..",
    ".kwpk......kpwk.",
    ".kwppk....kppwk.",
    ".kwwwkkkkkkwwwk.",
    ".kwwwwwwwwwwwwk.",
    "kwwwwwwwwwwwwwwk",
    "kwwweewwwweewwwk",
    "kwwweewwwweewwwk",
    "kwbwwwwnnwwwwbwk",
    "kwwwwwkwwkwwwwwk",
    ".kwwwwwkkwwwwwk.",
    "..kkwwwwwwwwkk..",
    "..kccccaacccck..",
    ".kwwwwwaawwwwwk.",
    ".kWwwwwwwwwwwWk.",
    ".kWwwwwwwwwwwWk.",
  ],
  palette: {
    k: "#2a1f3d",
    w: "#fbf8f4",
    W: "#e4dcd6",
    p: "#f6b8c6",
    e: "#1d1626",
    n: "#1d1626",
    b: "#f7a8bb",
    c: "#8b5cf6",
    a: "#ffd166",
  },
};

// 만수도령: 검은 갓(보라 띠)을 쓴 하얀 강아지, 늘어진 귀, 흰 동정과 분홍 고름을 단 보라색 한복
const MANSU_DORYEONG: Sprite = {
  rows: [
    "......gggg......",
    "......ghgg......",
    "......vvvv......",
    "GGGGGGGGGGGGGGGG",
    "kWWkwwwwwwwwkWWk",
    "kWWkwwwwwwwwkWWk",
    "kWWkweewweewkWWk",
    "kWWkweewweewkWWk",
    "kWWkbwwnnwwbkWWk",
    "kWWkwwwkkwwwkWWk",
    ".kk.kwwwwwwk.kk.",
    ".....kkkkkk.....",
    "...kvvwwwwvvk...",
    ".kvvvvvwwvvvvvk.",
    ".kvVvvvrrvvvVvk.",
    ".kvVvvvrvvvvVvk.",
  ],
  palette: {
    k: "#2a1f3d",
    g: "#1d1626",
    h: "#4a4066",
    G: "#0f0b16",
    w: "#fbf8f4",
    W: "#e4dcd6",
    e: "#1d1626",
    n: "#1d1626",
    b: "#f7a8bb",
    v: "#9b6bd6",
    V: "#6d43a8",
    r: "#f6b8c6",
  },
};

export const AGENT_SPRITES: Record<AgentId, Sprite> = {
  manager: MANAGER,
  backend: BACKEND,
  frontend: FRONTEND,
  data_analyst: DATA_ANALYST,
  designer: DESIGNER,
  qa: QA,
  saju: MANSU_DORYEONG,
  ceo_mansu: CEO_MANSU,
};

// 회원 캐릭터: 펭귄(남색 등·흰 배), 사막여우(큰 귀·모래색 털), 고양이(회색 줄무늬)
const PENGUIN: Sprite = {
  rows: [
    "................",
    ".....kkkkkk.....",
    "...kknnnnnnkk...",
    "..knnnnnnnnnnk..",
    "..knwwwnnwwwnk..",
    ".knwwwwwwwwwwnk.",
    ".knwwewwwwewwnk.",
    ".knwwewwwwewwnk.",
    ".knwbwwoowwbwnk.",
    ".knnwwwoowwwnnk.",
    "..knnwwwwwwnnk..",
    ".knnccccccccnnk.",
    "knnnwwwwwwwwnnnk",
    "knnwwwwwwwwwwnnk",
    "knnwwwwwwwwwwnnk",
    "kknwwwwwwwwwwnkk",
  ],
  palette: { k: "#1d1626", n: "#33456e", w: "#fbf8f4", e: "#1d1626", o: "#f59e2e", b: "#f7a8bb", c: "#5fb3e6" },
};

const FENNEC_FOX: Sprite = {
  rows: [
    "kk............kk",
    "kfkk........kkfk",
    "kfpfk......kfpfk",
    "kfppfk....kfppfk",
    "kfpppfk..kfpppfk",
    ".kfppfkkkkfppfk.",
    ".kffffffffffffk.",
    "..kffffffffffk..",
    "..kffeffffeffk..",
    "..kwfeffffefwk..",
    "..kwwwwnnwwwwk..",
    "...kwwwkkwwwk...",
    "....kkwwwwkk....",
    "...kffwwwwffk...",
    "..kfffwwwwfffk..",
    "..kfffwwwwfffk..",
  ],
  palette: { k: "#3b2a2a", f: "#eebf82", p: "#f6b8c6", w: "#fff6e6", e: "#1d1626", n: "#1d1626" },
};

const CAT: Sprite = {
  rows: [
    "................",
    "..kk........kk..",
    ".kgpk......kpgk.",
    ".kgppkkkkkkppgk.",
    ".kggggsggsggggk.",
    ".kggggsggsggggk.",
    "kggggggggggggggk",
    "kgggyeggggyegggk",
    "kgggyeggggyegggk",
    "ksgwwwwnnwwwwgsk",
    "kggwwwkwwkwwwggk",
    ".kggwwwwwwwwggk.",
    "..kkggggggggkk..",
    "..krrrrrrrrrrk..",
    ".kgggwwwwwwgggk.",
    ".ksggwwwwwwggsk.",
  ],
  palette: { k: "#2a1f3d", g: "#a9adb8", s: "#747a8a", w: "#fbf8f4", p: "#f6b8c6", y: "#f2c84b", e: "#1d1626", n: "#e58a9b", r: "#e25555" },
};

export const CHARACTER_SPRITES: Record<CharacterKey, Sprite> = {
  // 강아지는 기존 공식 만수 캐릭터를 그대로 씁니다.
  dog: CEO_MANSU,
  penguin: PENGUIN,
  fennec_fox: FENNEC_FOX,
  cat: CAT,
};

export type PixelRun = { x: number; y: number; width: number; color: string };

/** 같은 색이 이어지는 가로 픽셀을 하나의 사각형으로 묶어 SVG 요소 수를 줄입니다. */
export function spriteRuns(sprite: Sprite): PixelRun[] {
  const runs: PixelRun[] = [];
  sprite.rows.slice(0, SIZE).forEach((row, y) => {
    let x = 0;
    while (x < row.length) {
      const key = row[x];
      const color = sprite.palette[key];
      let end = x + 1;
      while (end < row.length && row[end] === key) end += 1;
      if (key !== "." && color) runs.push({ x, y, width: end - x, color });
      x = end;
    }
  });
  return runs;
}

export const SPRITE_SIZE = SIZE;
