// 만수도령 사주방 전용 스타일(동양 판타지: 짙은 남보라·금·아이보리·연보라). 사주 화면에서만 씁니다.

/** 한자·제목용 명조 계열 글꼴(사용자 기기에 있는 글꼴만 사용, 외부 글꼴 다운로드 없음) */
export const SERIF = "[font-family:'Noto_Serif_KR','Nanum_Myeongjo','Batang','AppleMyungjo',serif]";

/** 사주방 배경: 남보라 밤하늘 + 은은한 금빛·연보라 빛 */
export const SAJU_BACKGROUND =
  "bg-[#15102a] bg-[radial-gradient(ellipse_at_top,rgba(120,92,200,0.22),transparent_55%),radial-gradient(ellipse_at_bottom,rgba(217,180,90,0.08),transparent_60%)] text-[#f7efdc]";

/** 금테 액자 안쪽 바탕(테두리·모서리 장식은 SajuFrame 컴포넌트가 그립니다) */
export const PANEL = "relative bg-[#1f1838]/92";

export const GOLD_TEXT = "text-[#e3c272]";
export const IVORY_TEXT = "text-[#f7efdc]";
export const LAVENDER_TEXT = "text-[#c9b6ef]";
export const MUTED_TEXT = "text-[#a99cc9]";
export const INK_TEXT = "text-[#2a1f3d]";

/**
 * 오행 색(전통 오행 색을 밤 배경에 맞게 조정): 목 청록, 화 주홍, 토 황토, 금 백은, 수 청보라
 * - text/bg/border/bar: 어두운 바탕 위 글자·막대
 * - tile: 사주팔자 칸(색을 채운 바탕 + 먹색 글자)
 */
export const ELEMENT_STYLE: Record<string, { text: string; bg: string; border: string; bar: string; tile: string }> = {
  wood: {
    text: "text-[#8fd1a6]",
    bg: "bg-[#2f7a57]/20",
    border: "border-[#8fd1a6]/45",
    bar: "bg-[#7fa86f]",
    tile: "bg-linear-to-b from-[#9dbb86] to-[#6f9460] border-[#cfe3b8]/60",
  },
  fire: {
    text: "text-[#f0958a]",
    bg: "bg-[#a8403a]/20",
    border: "border-[#f0958a]/45",
    bar: "bg-[#c8716b]",
    tile: "bg-linear-to-b from-[#d88a80] to-[#b4615b] border-[#f3c0b8]/60",
  },
  earth: {
    text: "text-[#e6bd6a]",
    bg: "bg-[#8a6424]/22",
    border: "border-[#e6bd6a]/45",
    bar: "bg-[#c9a05a]",
    tile: "bg-linear-to-b from-[#e3c27c] to-[#c39a52] border-[#f4dfae]/60",
  },
  metal: {
    text: "text-[#ece7da]",
    bg: "bg-[#8d8a80]/20",
    border: "border-[#ece7da]/40",
    bar: "bg-[#d9cfbd]",
    tile: "bg-linear-to-b from-[#f6efe0] to-[#ddd2bd] border-[#fffaf0]/70",
  },
  water: {
    text: "text-[#a9b0f0]",
    bg: "bg-[#3d4aa0]/22",
    border: "border-[#a9b0f0]/45",
    bar: "bg-[#8a88d2]",
    tile: "bg-linear-to-b from-[#9d9ce0] to-[#716fbd] border-[#cfcff6]/60",
  },
};

export function elementStyle(element: string) {
  return ELEMENT_STYLE[element] ?? ELEMENT_STYLE.metal;
}
