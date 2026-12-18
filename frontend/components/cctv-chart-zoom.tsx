"use client";

import { useRef, type ReactNode } from "react";

export function CctvChartZoom({ children }: { children: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null);

  return (
    <>
      <div className="space-y-2">
        <div className="flex justify-end">
          <button type="button"
            onClick={() => dialog.current?.showModal()}
            className="border border-violet-400 px-3 py-1 text-xs text-violet-400">
            확대 보기
          </button>
        </div>
        {children}
      </div>

      <dialog ref={dialog}
        aria-label="그래프 확대"
        className="m-auto max-h-[90vh] w-[95vw] max-w-[1200px] overflow-auto border-2 border-violet-400 bg-card p-6 text-foreground backdrop:bg-black/80">
        <div className="mb-4 flex justify-between">
          <h3 className="font-bold">그래프 상세보기</h3>
          <button type="button"
            onClick={() => dialog.current?.close()}
            className="border px-3 py-1">
            닫기
          </button>
        </div>
        {children}
      </dialog>
    </>
  );
}
