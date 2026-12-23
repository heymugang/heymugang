import { AGENT_SPRITES, CHARACTER_SPRITES, SPRITE_SIZE, spriteRuns, type Sprite } from "@/lib/office-sprites";
import type { AgentId } from "@/lib/office-types";
import type { CharacterKey } from "@/store/auth-store";

type PixelSpriteProps = {
  agent: AgentId;
  className?: string;
  title?: string;
};

/** 독립 SVG 로 그리는 픽셀 캐릭터(카드 프로필용). */
export function PixelSprite({ agent, className, title }: PixelSpriteProps) {
  return (
    <svg
      viewBox={`0 0 ${SPRITE_SIZE} ${SPRITE_SIZE}`}
      shapeRendering="crispEdges"
      className={className}
      role={title ? "img" : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
    >
      <SpritePixels agent={agent} />
    </svg>
  );
}

/** 다른 SVG(오피스 장면) 안에 끼워 넣는 픽셀 캐릭터. 좌표는 스프라이트 기준 0~16 입니다. */
export function SpritePixels({ agent }: { agent: AgentId }) {
  return <Pixels sprite={AGENT_SPRITES[agent]} />;
}

/** 회원 캐릭터(표시 이름 옆 장식용). */
export function CharacterSprite({ character, className }: { character: CharacterKey; className?: string }) {
  return (
    <svg
      viewBox={`0 0 ${SPRITE_SIZE} ${SPRITE_SIZE}`}
      shapeRendering="crispEdges"
      className={className}
      aria-hidden="true"
    >
      <Pixels sprite={CHARACTER_SPRITES[character]} />
    </svg>
  );
}

function Pixels({ sprite }: { sprite: Sprite }) {
  return (
    <>
      {spriteRuns(sprite).map((run) => (
        <rect
          key={`${run.x}-${run.y}`}
          x={run.x}
          y={run.y}
          width={run.width}
          height={1}
          fill={run.color}
        />
      ))}
    </>
  );
}
