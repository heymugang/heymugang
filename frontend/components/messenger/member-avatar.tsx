import { Users } from "lucide-react";
import { CharacterSprite } from "@/components/pixel-sprite";
import type { CharacterKey } from "@/store/auth-store";

const SIZES = { sm: "size-7", md: "size-9", lg: "size-11" } as const;

/** 팀원 아바타: 기존 동물 캐릭터(새 캐릭터 없음). 캐릭터가 없으면 이름 첫 글자 */
export function MemberAvatar({
  character,
  name,
  online,
  size = "md",
}: {
  character: CharacterKey | null;
  name: string;
  online?: boolean;
  size?: keyof typeof SIZES;
}) {
  return (
    <span className={`relative inline-flex shrink-0 ${SIZES[size]}`}>
      <span className="flex size-full items-center justify-center overflow-hidden rounded-full bg-[#efe6fd] ring-1 ring-violet-200 dark:bg-violet-950/60 dark:ring-violet-800/60">
        {character ? (
          <CharacterSprite character={character} className="size-[78%]" />
        ) : (
          <span aria-hidden="true" className="text-xs font-semibold text-violet-700 dark:text-violet-200">
            {name.slice(0, 1)}
          </span>
        )}
      </span>
      {online !== undefined && (
        <span
          className={`absolute right-0 bottom-0 size-2.5 rounded-full ring-2 ring-background ${
            online ? "bg-emerald-500" : "bg-zinc-300 dark:bg-zinc-600"
          }`}
        >
          <span className="sr-only">{online ? "근무 중" : "자리 비움"}</span>
        </span>
      )}
    </span>
  );
}

/** 그룹·전체 팀 방 아이콘 */
export function GroupAvatar({ size = "md" }: { size?: keyof typeof SIZES }) {
  return (
    <span
      className={`inline-flex shrink-0 items-center justify-center rounded-full bg-[#DBC5FA] text-violet-900 ${SIZES[size]}`}
    >
      <Users aria-hidden="true" className="size-[50%]" />
    </span>
  );
}
