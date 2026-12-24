"use client";

import { useState, type FormEvent } from "react";
import { MemberAvatar } from "@/components/messenger/member-avatar";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { createGroup, inviteMembers, renameRoom } from "@/lib/messenger-actions";
import { MAX_ROOM_NAME_LENGTH, type MessengerMember } from "@/lib/messenger-types";
import { useMessengerStore } from "@/store/messenger-store";

export type RoomDialog = { kind: "create" } | { kind: "invite"; roomId: string } | { kind: "rename"; roomId: string } | null;

function MemberPicker({
  members,
  selected,
  onToggle,
}: {
  members: MessengerMember[];
  selected: Set<string>;
  onToggle: (key: string) => void;
}) {
  if (members.length === 0) return <p className="text-[15px] text-muted-foreground">초대할 수 있는 팀원이 없습니다.</p>;
  return (
    <ul className="max-h-56 space-y-1 overflow-y-auto">
      {members.map((member) => (
        <li key={member.member_key}>
          <label className="flex cursor-pointer items-center gap-3 rounded-lg px-2 py-1.5 hover:bg-muted">
            <input
              type="checkbox"
              checked={selected.has(member.member_key)}
              onChange={() => onToggle(member.member_key)}
              className="size-5 accent-violet-500"
            />
            <MemberAvatar character={member.character_key} name={member.display_name} online={member.online} size="sm" />
            <span className="text-base">{member.display_name}</span>
            <span className="ml-auto text-xs text-muted-foreground uppercase">{member.role}</span>
          </label>
        </li>
      ))}
    </ul>
  );
}

export function RoomDialogs({ dialog, onClose }: { dialog: RoomDialog; onClose: () => void }) {
  return (
    <Dialog open={dialog !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-md">
        {dialog?.kind === "create" && <CreateGroupForm onDone={onClose} />}
        {dialog?.kind === "invite" && <InviteForm roomId={dialog.roomId} onDone={onClose} />}
        {dialog?.kind === "rename" && <RenameForm roomId={dialog.roomId} onDone={onClose} />}
      </DialogContent>
    </Dialog>
  );
}

function useToggleSet() {
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const toggle = (key: string) =>
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  return [selected, toggle] as const;
}

function CreateGroupForm({ onDone }: { onDone: () => void }) {
  const members = useMessengerStore((state) => state.members);
  const me = useMessengerStore((state) => state.me);
  const [name, setName] = useState("");
  const [selected, toggle] = useToggleSet();
  const [busy, setBusy] = useState(false);
  const others = members.filter((m) => m.member_key !== me);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    const room = await createGroup(name, [...selected]);
    setBusy(false);
    if (room) onDone();
  }

  return (
    <form onSubmit={(event) => void submit(event)} className="grid gap-4">
      <DialogHeader>
        <DialogTitle>새 그룹 대화</DialogTitle>
        <DialogDescription>함께 이야기할 팀원을 골라 주세요. 초대된 팀원은 초대된 뒤의 대화부터 봅니다.</DialogDescription>
      </DialogHeader>
      <div className="grid gap-2">
        <Label htmlFor="messenger-group-name">대화방 이름</Label>
        <Input
          id="messenger-group-name"
          value={name}
          maxLength={MAX_ROOM_NAME_LENGTH}
          onChange={(event) => setName(event.target.value)}
          placeholder="예: 디자인 회의"
          autoFocus
        />
      </div>
      <MemberPicker members={others} selected={selected} onToggle={toggle} />
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          취소
        </Button>
        <Button type="submit" disabled={busy || !name.trim() || selected.size === 0}>
          만들기
        </Button>
      </DialogFooter>
    </form>
  );
}

function InviteForm({ roomId, onDone }: { roomId: string; onDone: () => void }) {
  const members = useMessengerStore((state) => state.members);
  const room = useMessengerStore((state) => state.rooms[roomId]);
  const [selected, toggle] = useToggleSet();
  const [busy, setBusy] = useState(false);
  const candidates = members.filter((m) => !room?.member_keys.includes(m.member_key));

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    const updated = await inviteMembers(roomId, [...selected]);
    setBusy(false);
    if (updated) onDone();
  }

  return (
    <form onSubmit={(event) => void submit(event)} className="grid gap-4">
      <DialogHeader>
        <DialogTitle>팀원 초대</DialogTitle>
        <DialogDescription>초대된 팀원은 초대된 뒤의 대화부터 볼 수 있습니다.</DialogDescription>
      </DialogHeader>
      <MemberPicker members={candidates} selected={selected} onToggle={toggle} />
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          취소
        </Button>
        <Button type="submit" disabled={busy || selected.size === 0}>
          초대
        </Button>
      </DialogFooter>
    </form>
  );
}

function RenameForm({ roomId, onDone }: { roomId: string; onDone: () => void }) {
  const current = useMessengerStore((state) => state.rooms[roomId]?.name ?? "");
  const [name, setName] = useState(current);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    const updated = await renameRoom(roomId, name);
    setBusy(false);
    if (updated) onDone();
  }

  return (
    <form onSubmit={(event) => void submit(event)} className="grid gap-4">
      <DialogHeader>
        <DialogTitle>대화방 이름 바꾸기</DialogTitle>
        <DialogDescription>바꾼 이름은 참여한 모든 팀원에게 보입니다.</DialogDescription>
      </DialogHeader>
      <div className="grid gap-2">
        <Label htmlFor="messenger-room-name">대화방 이름</Label>
        <Input
          id="messenger-room-name"
          value={name}
          maxLength={MAX_ROOM_NAME_LENGTH}
          onChange={(event) => setName(event.target.value)}
          autoFocus
        />
      </div>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          취소
        </Button>
        <Button type="submit" disabled={busy || !name.trim() || name.trim() === current}>
          저장
        </Button>
      </DialogFooter>
    </form>
  );
}
