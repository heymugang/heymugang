import type { CSSProperties } from "react";
import Image from "next/image";
import type { CharacterKey } from "@/store/auth-store";

// 원본 이미지(1116×369)를 자르거나 고치지 않고 왼쪽·오른쪽 절반으로 나눠 보여 줍니다.
// 넓은 화면에서는 두 절반이 이어져 원본 한 장이 되고, 좁은 화면에서는 위아래로 쌓여 명패를 읽을 수 있습니다.
const IMAGE_WIDTH = 1116;
const IMAGE_HEIGHT = 369;
const HALF_WIDTH = IMAGE_WIDTH / 2;

// 명패 위치: 원본 이미지에서 잰 책상 앞면의 중심(px). 비율로 바꿔 쓰므로 화면 크기가 바뀌어도 책상에 붙어 있습니다.
const NAMEPLATE_WIDTH = 134;
const NAMEPLATE_CENTER_Y = 296;
// 명패 위 대화 버튼의 높이(px, 원본 기준). 명패 크기와 비슷하게 잡아 명패를 눌러도 열립니다.
const NAMEPLATE_HEIGHT = 64;

/** 원본 이미지에서 잰 캐릭터 영역(px, 각 절반 기준). 공석일 때 이 영역만 반투명하게 가립니다. */
type SeatArea = { left: number; top: number; width: number; height: number };

// title·job 은 화면 표시용이며 권한과 관계없습니다(실제 권한은 백엔드가 확인).
type Desk = { character: CharacterKey; name: string; title: string; job: string; center_x: number; seat: SeatArea };

const HALVES: { offsetClass: string; alt: string; desks: Desk[] }[] = [
  {
    offsetClass: "",
    alt: "달빛이 비치는 라벤더색 사무실 책상에 앉은 만수 강아지와 목도리를 두른 펭귄",
    desks: [
      {
        character: "dog",
        name: "Heymugang",
        title: "CEO · OWNER",
        job: "FE · Frontend",
        center_x: 155,
        seat: { left: 108, top: 58, width: 160, height: 194 },
      },
      {
        character: "penguin",
        name: "Kwonsee",
        title: "ADMIN",
        job: "AA · Architect",
        center_x: 425,
        seat: { left: 372, top: 108, width: 166, height: 144 },
      },
    ],
  },
  {
    offsetClass: "-translate-x-1/2",
    alt: "나란히 놓인 책상에 앉은 사막여우와 회색 줄무늬 고양이",
    desks: [
      {
        character: "fennec_fox",
        name: "Kivikibi",
        title: "ADMIN",
        job: "DBA · Database",
        center_x: 683 - HALF_WIDTH,
        seat: { left: 578 - HALF_WIDTH, top: 70, width: 210, height: 182 },
      },
      {
        character: "cat",
        name: "Askdamby",
        title: "ADMIN",
        job: "DEV · Backend",
        center_x: 944 - HALF_WIDTH,
        seat: { left: 858 - HALF_WIDTH, top: 92, width: 154, height: 160 },
      },
    ],
  },
];

/** 자리별 접속 여부. 값이 없으면(확인 전·설정 전) 원래 그림을 그대로 보여 줍니다. */
export type SeatOnline = Partial<Record<CharacterKey, boolean>>;

function percentX(px: number) {
  return `${(px / HALF_WIDTH) * 100}%`;
}

function percentY(px: number) {
  return `${(px / IMAGE_HEIGHT) * 100}%`;
}

function nameplateStyle(desk: Desk): CSSProperties {
  return {
    left: percentX(desk.center_x),
    top: percentY(NAMEPLATE_CENTER_Y),
    minWidth: percentX(NAMEPLATE_WIDTH),
  };
}

function seatStyle(seat: SeatArea): CSSProperties {
  return {
    left: percentX(seat.left),
    top: percentY(seat.top),
    width: percentX(seat.width),
    height: percentY(seat.height),
  };
}

/**
 * HEYMUGANG OFFICE 일러스트와 책상 명패, 자리 상태.
 * onOpenChat 이 있으면(OWNER·ADMIN) 캐릭터·명패 위에 투명 버튼을 겹쳐 1:1 대화를 엽니다. 그림·명패·배치는 바꾸지 않습니다.
 */
export function OfficeIllustration({
  online = {},
  onOpenChat,
}: {
  online?: SeatOnline;
  onOpenChat?: (character: CharacterKey) => void;
}) {
  return (
    <div className="@container/office w-full max-w-[1116px]">
      <div className="grid gap-1 overflow-hidden rounded-xl border-2 border-violet-400/50 bg-violet-400/50 shadow-[0_8px_30px_-12px_rgba(139,92,246,0.55)] @2xl/office:grid-cols-2 @2xl/office:gap-0">
        {HALVES.map((half) => (
          <div key={half.alt} className="@container/desks relative aspect-[558/369] overflow-hidden">
            <Image
              src="/images/heymugang-office.png"
              alt={half.alt}
              width={IMAGE_WIDTH}
              height={IMAGE_HEIGHT}
              unoptimized
              priority
              className={`h-full w-[200%] max-w-none ${half.offsetClass}`}
            />
            {half.desks.map((desk) => (
              <SeatStatus key={`seat-${desk.name}`} desk={desk} online={online[desk.character]} />
            ))}
            {half.desks.map((desk) => (
              <Nameplate key={desk.name} desk={desk} online={online[desk.character]} />
            ))}
            {onOpenChat &&
              half.desks.map((desk) => (
                <ChatHotspots key={`chat-${desk.name}`} desk={desk} onOpen={() => onOpenChat(desk.character)} />
              ))}
          </div>
        ))}
      </div>
    </div>
  );
}

/** 캐릭터 자리와 명패 위의 투명 버튼(보이는 변화 없음, 키보드 포커스 때만 테두리) */
function ChatHotspots({ desk, onOpen }: { desk: Desk; onOpen: () => void }) {
  const hotspot = "absolute cursor-pointer rounded-md bg-transparent outline-none focus-visible:ring-2 focus-visible:ring-violet-300";
  const label = `${desk.name}와 1:1 대화 열기`;
  return (
    <>
      <button type="button" aria-label={label} onClick={onOpen} style={seatStyle(desk.seat)} className={hotspot} />
      <button
        type="button"
        aria-label={label}
        tabIndex={-1}
        onClick={onOpen}
        style={{
          left: percentX(desk.center_x - NAMEPLATE_WIDTH / 2),
          top: percentY(NAMEPLATE_CENTER_Y - NAMEPLATE_HEIGHT / 2),
          width: percentX(NAMEPLATE_WIDTH),
          height: percentY(NAMEPLATE_HEIGHT),
        }}
        className={hotspot}
      />
    </>
  );
}

function SeatStatus({ desk, online }: { desk: Desk; online: boolean | undefined }) {
  if (online === undefined) return null;
  const labelClass =
    "rounded-full px-[max(6px,1.6cqw)] py-[max(1px,0.4cqw)] text-[length:max(9px,1.9cqw)] leading-tight font-semibold whitespace-nowrap shadow-sm";
  return (
    <div
      aria-hidden="true"
      style={seatStyle(desk.seat)}
      className={`absolute flex justify-center transition-[background-color,backdrop-filter] duration-700 ${
        online
          ? "items-start"
          : "items-center rounded-t-[22%] bg-[#e7dcf4]/80 backdrop-blur-[3px] [mask-image:linear-gradient(to_bottom,black_70%,transparent)]"
      }`}
    >
      {online ? (
        <span className={`${labelClass} flex items-center gap-1 bg-white/85 text-emerald-800`}>
          <span className="size-[max(5px,1cqw)] rounded-full bg-emerald-500 shadow-[0_0_0_2px_rgba(16,185,129,0.25)]" />
          근무 중
        </span>
      ) : (
        <span className={`${labelClass} bg-violet-900/75 text-violet-50`}>자리 비움</span>
      )}
    </div>
  );
}

function Nameplate({ desk, online }: { desk: Desk; online: boolean | undefined }) {
  const screwClass = "absolute top-1/2 size-[max(3px,0.8cqw)] -translate-y-1/2 rounded-full bg-[#7a5424] shadow-[inset_0_1px_0_#4d3212,0_1px_0_#fff0c2]";
  return (
    <p
      style={nameplateStyle(desk)}
      className="absolute flex -translate-x-1/2 -translate-y-1/2 flex-col items-center rounded-[3px] border border-[#7a5424] bg-[linear-gradient(170deg,#f7e2a8_0%,#ddb566_32%,#c2924a_58%,#e6c47c_82%,#b98a43_100%)] px-[max(9px,2.6cqw)] py-[max(2px,0.6cqw)] text-center font-serif whitespace-nowrap text-[#3f2710] shadow-[inset_0_1px_0_#fff3cf,inset_0_-1px_0_#8f6630,0_2px_4px_rgba(50,24,50,0.55)] [text-shadow:0_1px_0_rgba(255,243,207,0.65)]"
    >
      <span aria-hidden="true" className={`${screwClass} left-[max(3px,0.8cqw)]`} />
      <span className="text-[length:max(11px,2.8cqw)] leading-[1.15] font-bold tracking-wide">{desk.name}</span>
      <span className="text-[length:max(8px,1.8cqw)] leading-[1.2] font-semibold tracking-[0.12em]">{desk.title}</span>
      <span className="text-[length:max(8px,1.65cqw)] leading-[1.2] font-medium tracking-[0.06em] text-[#5a3a17]">{desk.job}</span>
      {online !== undefined && <span className="sr-only">{online ? "근무 중" : "자리 비움"}</span>}
      <span aria-hidden="true" className={`${screwClass} right-[max(3px,0.8cqw)]`} />
    </p>
  );
}
