import type { ReactNode } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";

/** 권한이 없는 역할에게 보여 주는 안내. children: 대신 갈 수 있는 페이지 버튼 */
export function AccessDenied({ message, children }: { message: string; children?: ReactNode }) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center bg-background p-6 text-center">
      <h1 className="text-xl font-semibold">접근 권한이 없습니다</h1>
      <p className="mt-2 text-sm text-muted-foreground">{message}</p>
      <div className="mt-5 flex gap-3">
        <Button asChild variant="outline">
          <Link href="/">홈으로 이동</Link>
        </Button>
        {children}
      </div>
    </div>
  );
}
