import type { CSSProperties } from "react";
import Image from "next/image";
import { OFFICE_AGENTS } from "@/lib/office-agents";
import type { AgentId, OfficeAgent } from "@/lib/office-types";
import ownerOffice from "@/public/images/owner-office.png";

// OWNER 화면 오피스 그림(원본 1671×941). 그림은 자르지 않고, 클릭 영역은 원본에서 잰 px 를 %로 바꿔 올립니다.
// 감싸는 상자의 비율이 그림과 같아야 영역이 그림에 맞습니다: aspect-[1671/941]
const IMAGE_WIDTH = 1671;
const IMAGE_HEIGHT = 941;

/** 원본 그림에서 잰 클릭 영역(px) */
type Area = { left: number; top: number; width: number; height: number };

const CEO_DESK: Area = { left: 668, top: 658, width: 332, height: 156 };
const SAJU_ROOM: Area = { left: 1268, top: 198, width: 335, height: 370 };

// 아래 줄의 VACANT 2자리(top 약 500px)는 클릭 영역을 두지 않습니다.
const AGENT_AREAS: { id: AgentId; area: Area }[] = [
  { id: "architect", area: { left: 70, top: 200, width: 320, height: 365 } },
  { id: "gamer", area: { left: 515, top: 207, width: 185, height: 144 } },
  { id: "dba", area: { left: 738, top: 207, width: 185, height: 144 } },
  { id: "developer", area: { left: 958, top: 207, width: 185, height: 144 } },
  { id: "operator", area: { left: 515, top: 354, width: 185, height: 138 } },
  { id: "publisher", area: { left: 738, top: 354, width: 185, height: 138 } },
  { id: "devops", area: { left: 958, top: 354, width: 185, height: 138 } },
  { id: "zero_trust", area: { left: 515, top: 493, width: 185, height: 126 } },
];

function areaStyle(area: Area): CSSProperties {
  return {
    left: `${(area.left / IMAGE_WIDTH) * 100}%`,
    top: `${(area.top / IMAGE_HEIGHT) * 100}%`,
    width: `${(area.width / IMAGE_WIDTH) * 100}%`,
    height: `${(area.height / IMAGE_HEIGHT) * 100}%`,
  };
}

const HOTSPOT_CLASS =
  "absolute cursor-pointer rounded-lg outline-none transition-[background-color,box-shadow] hover:bg-amber-200/15 hover:ring-2 hover:ring-amber-300/90 focus-visible:bg-amber-200/15 focus-visible:ring-4 focus-visible:ring-amber-300";

type OwnerOfficeSceneProps = {
  unreadCount: number;
  onMailboxClick: () => void;
  onSajuClick: () => void;
  onAgentClick: (agent: OfficeAgent) => void;
};

export function OwnerOfficeScene({ unreadCount, onMailboxClick, onSajuClick, onAgentClick }: OwnerOfficeSceneProps) {
  return (
    <div className="relative h-full w-full">
      <Image
        src={ownerOffice}
        alt="보라색 픽셀 아트 사무실. 왼쪽은 Architect 사무실, 가운데는 에이전트 책상 7자리와 공석 2자리, 오른쪽은 만수도령의 사주방, 아래 입구는 CEO 만수의 안내 데스크입니다."
        sizes="(min-width: 1152px) 1152px, 100vw"
        priority
        className="block h-full w-full"
      />

      <button
        type="button"
        onClick={onMailboxClick}
        style={areaStyle(CEO_DESK)}
        aria-label={
          unreadCount > 0 ? `CEO Mansu 우편함 열기, 읽지 않은 메일 ${unreadCount}통` : "CEO Mansu 우편함 열기"
        }
        className={HOTSPOT_CLASS}
      >
        {unreadCount > 0 && (
          <span
            aria-hidden="true"
            className="absolute top-[4%] right-[4%] inline-flex min-w-[1.25rem] items-center justify-center rounded-full bg-red-500 px-1.5 py-0.5 text-[10px] leading-none font-bold text-white shadow-md ring-2 ring-white/80 sm:text-xs"
          >
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      <button
        type="button"
        onClick={onSajuClick}
        style={areaStyle(SAJU_ROOM)}
        aria-label="만수도령 사주 요청 관리로 이동"
        className={HOTSPOT_CLASS}
      />

      {AGENT_AREAS.map(({ id, area }) => {
        const agent = OFFICE_AGENTS.find((item) => item.id === id);
        if (!agent) return null;
        return (
          <button
            key={id}
            type="button"
            onClick={() => onAgentClick(agent)}
            style={areaStyle(area)}
            aria-label={`${agent.name} 정보 보기`}
            className={HOTSPOT_CLASS}
          />
        );
      })}
    </div>
  );
}
