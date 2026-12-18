"use client";

import { Info } from "lucide-react";
import { StatusBadge } from "@/components/office-agent-card";
import { PixelSprite } from "@/components/pixel-sprite";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { OfficeAgent } from "@/lib/office-types";

type OfficeAgentDialogProps = {
  agent: OfficeAgent | null;
  onClose: () => void;
};

export function OfficeAgentDialog({ agent, onClose }: OfficeAgentDialogProps) {
  return (
    <Dialog open={agent !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto rounded-xl border-2 border-violet-500/50 shadow-[4px_4px_0_0_oklch(0.7_0.15_295/0.7)] sm:max-w-md">
        {agent && (
          <>
            <DialogHeader className="flex-row items-center gap-4 text-left">
              <span
                aria-hidden="true"
                className="flex size-20 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-gradient-to-b from-[#2a2046] to-[#3a2a52]"
              >
                <PixelSprite agent={agent.id} className="size-[4.5rem] translate-y-1.5" />
              </span>
              <div className="grid gap-1.5">
                <DialogTitle className="text-xl">{agent.name}</DialogTitle>
                <DialogDescription>
                  {agent.role} · {agent.summary}
                </DialogDescription>
                <div>
                  <StatusBadge status={agent.status} />
                </div>
              </div>
            </DialogHeader>

            {agent.is_mock && (
              <p className="flex items-start gap-2 rounded-lg border border-dashed border-muted-foreground/40 bg-muted/50 px-3 py-2 text-xs text-muted-foreground">
                <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                실제 AI 에이전트가 연동되기 전의 임시(Mock) 데이터입니다. 표시된 상태와 업무는 실제로 실행되지 않습니다.
              </p>
            )}

            <section className="grid gap-1">
              <h3 className="text-xs font-semibold text-muted-foreground">현재 업무</h3>
              <p className="text-sm">{agent.current_task}</p>
            </section>

            <section className="grid gap-1.5">
              <h3 className="text-xs font-semibold text-muted-foreground">담당 업무</h3>
              <ul className="grid gap-1 text-sm">
                {agent.responsibilities.map((item) => (
                  <li key={item} className="flex gap-2">
                    <span aria-hidden="true" className="mt-2 size-1.5 shrink-0 bg-violet-500" />
                    {item}
                  </li>
                ))}
              </ul>
            </section>

            <section className="grid gap-1.5">
              <h3 className="text-xs font-semibold text-muted-foreground">주요 기술</h3>
              <ul className="flex flex-wrap gap-1.5">
                {agent.skills.map((skill) => (
                  <li key={skill} className="rounded-md border px-2 py-0.5 text-xs text-muted-foreground">
                    {skill}
                  </li>
                ))}
              </ul>
            </section>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
