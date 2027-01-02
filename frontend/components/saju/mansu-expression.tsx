// 만수도령 표정 이미지(public/images/mansu-doryeong-expressions.webp, 2×2 배치)에서 한 칸만 잘라 보여 줍니다.
// 원본 그림을 그대로 쓰며 새로 그리거나 바꾸지 않습니다.

export type MansuMood = "thinking" | "surprised" | "happy" | "gentle";

const POSITION: Record<MansuMood, string> = {
  thinking: "0% 0%",
  surprised: "100% 0%",
  happy: "0% 100%",
  gentle: "100% 100%",
};

const ALT: Record<MansuMood, string> = {
  thinking: "눈을 감고 턱을 괴며 생각에 잠긴 만수도령",
  surprised: "눈을 동그랗게 뜨고 놀란 만수도령",
  happy: "두 앞발을 들고 활짝 웃는 만수도령",
  gentle: "턱을 괴고 다정하게 미소 짓는 만수도령",
};

export function MansuExpression({ mood, className = "" }: { mood: MansuMood; className?: string }) {
  return (
    <div
      role="img"
      aria-label={ALT[mood]}
      className={`aspect-[656/600] bg-[url('/images/mansu-doryeong-expressions.webp')] bg-[length:200%_200%] bg-no-repeat drop-shadow-[0_12px_24px_rgba(0,0,0,0.45)] ${className}`}
      style={{ backgroundPosition: POSITION[mood] }}
    />
  );
}
