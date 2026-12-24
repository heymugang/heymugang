"use client";

import { useMemo } from "react";
import { BellOff, Pin } from "lucide-react";
import { GroupAvatar, MemberAvatar } from "@/components/messenger/member-avatar";
import { openDirect, openRoom } from "@/lib/messenger-actions";
import { formatBadge, formatListTime } from "@/lib/messenger-format";
import type { MessengerMember, MessengerRoom } from "@/lib/messenger-types";
import { useMessengerStore } from "@/store/messenger-store";

function sortRooms(rooms: MessengerRoom[]): MessengerRoom[] {
  // 전체 팀 방 → 상단 고정 → 최근 대화 순(백엔드 정렬과 같은 기준, 화면 갱신 후에도 유지)
  return [...rooms].sort(
    (a, b) =>
      Number(a.kind !== "team") - Number(b.kind !== "team") ||
      Number(b.pinned) - Number(a.pinned) ||
      b.last_message_at.localeCompare(a.last_message_at),
  );
}

export function RoomList() {
  const rooms = useMessengerStore((state) => state.rooms);
  const members = useMessengerStore((state) => state.members);
  const me = useMessengerStore((state) => state.me);
  const typing = useMessengerStore((state) => state.typing);
  const sorted = useMemo(() => sortRooms(Object.values(rooms)), [rooms]);
  const byKey = useMemo(() => new Map(members.map((m) => [m.member_key, m])), [members]);
  const others = members.filter((m) => m.member_key !== me);

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {others.length > 0 && (
        <div className="border-b border-violet-100 px-3 py-2.5 dark:border-violet-900/40">
          <p className="mb-2 text-xs font-semibold tracking-wide text-muted-foreground">팀원 · OFFICE</p>
          <ul className="flex gap-3 overflow-x-auto pb-1">
            {others.map((member) => (
              <li key={member.member_key}>
                <button
                  type="button"
                  onClick={() => void openDirect(member.member_key)}
                  className="flex w-16 flex-col items-center gap-1 rounded-lg p-1 text-center outline-none hover:bg-violet-50 focus-visible:ring-2 focus-visible:ring-violet-400 dark:hover:bg-violet-950/40"
                  aria-label={`${member.display_name}와 1:1 대화 (${member.online ? "근무 중" : "자리 비움"})`}
                >
                  <MemberAvatar character={member.character_key} name={member.display_name} online={member.online} />
                  <span className="w-full truncate text-base text-foreground/80">{member.display_name}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
      <ul className="min-h-0 flex-1 overflow-y-auto py-1" aria-label="대화방 목록">
        {sorted.map((room) => (
          <li key={room.room_id}>
            <RoomRow room={room} me={me} byKey={byKey} typing={(typing[room.room_id] ?? []).length > 0} />
          </li>
        ))}
        {sorted.length === 0 && (
          <li className="px-4 py-10 text-center text-[15px] text-muted-foreground">대화방을 불러오는 중…</li>
        )}
      </ul>
    </div>
  );
}

function RoomRow({
  room,
  me,
  byKey,
  typing,
}: {
  room: MessengerRoom;
  me: string | null;
  byKey: Map<string, MessengerMember>;
  typing: boolean;
}) {
  const other = room.kind === "direct" ? byKey.get(room.member_keys.find((key) => key !== me) ?? "") : undefined;
  const last = room.last_message;
  const preview = typing
    ? "입력 중…"
    : !last
      ? "아직 대화가 없습니다."
      : last.deleted
        ? "삭제된 메시지입니다."
        : room.kind === "direct"
          ? last.preview
          : `${last.sender_key === me ? "나" : last.sender_name}: ${last.preview}`;

  return (
    <button
      type="button"
      onClick={() => void openRoom(room.room_id)}
      className="flex w-full items-center gap-3 px-3 py-2.5 text-left outline-none hover:bg-violet-50/70 focus-visible:bg-violet-50 dark:hover:bg-violet-950/30 dark:focus-visible:bg-violet-950/40"
    >
      {other ? (
        <MemberAvatar character={other.character_key} name={other.display_name} online={other.online} />
      ) : (
        <GroupAvatar />
      )}
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-1">
          <span className="truncate text-base font-semibold">{room.name}</span>
          {room.kind !== "direct" && (
            <span className="shrink-0 text-[13px] text-muted-foreground">{room.member_keys.length}</span>
          )}
          {room.pinned && <Pin aria-label="상단 고정" className="size-3.5 shrink-0 text-violet-500" />}
          {room.muted && <BellOff aria-label="알림 꺼짐" className="size-3.5 shrink-0 text-muted-foreground" />}
        </span>
        <span className={`block truncate text-[13px] ${typing ? "text-violet-600 dark:text-violet-300" : "text-muted-foreground"}`}>
          {preview}
        </span>
      </span>
      <span className="flex shrink-0 flex-col items-end gap-1">
        {last && <span className="text-xs text-muted-foreground">{formatListTime(room.last_message_at)}</span>}
        <span className="flex items-center gap-1">
          {room.mention_count > 0 && (
            <span
              className="inline-flex size-6 items-center justify-center rounded-full bg-[#DBC5FA] text-xs font-bold text-violet-950"
              title={`나를 부른 메시지 ${room.mention_count}개`}
            >
              @<span className="sr-only">나를 부른 메시지 {room.mention_count}개</span>
            </span>
          )}
          {room.unread_count > 0 && (
            <span
              className={`min-w-6 rounded-full px-1.5 text-center text-xs leading-6 font-semibold ${
                room.muted ? "bg-zinc-200 text-zinc-600 dark:bg-zinc-700 dark:text-zinc-200" : "bg-violet-500 text-white"
              }`}
            >
              {formatBadge(room.unread_count)}
              <span className="sr-only">개 읽지 않음</span>
            </span>
          )}
        </span>
      </span>
    </button>
  );
}
