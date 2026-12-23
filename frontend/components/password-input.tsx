"use client";

import { useState, type ComponentProps } from "react";
import { Eye, EyeOff } from "lucide-react";
import { Input } from "@/components/ui/input";

type PasswordInputProps = Omit<ComponentProps<typeof Input>, "type"> & {
  /** 표시/숨기기 버튼이 어떤 입력칸의 것인지 알려 주는 이름 */
  label: string;
};

/** 표시/숨기기 버튼이 있는 비밀번호 입력칸 */
export function PasswordInput({ label, ...props }: PasswordInputProps) {
  const [visible, setVisible] = useState(false);
  const toggleLabel = `${label} ${visible ? "숨기기" : "표시"}`;

  return (
    <div className="relative">
      <Input {...props} type={visible ? "text" : "password"} className="pr-9" />
      <button
        type="button"
        aria-label={toggleLabel}
        title={toggleLabel}
        onClick={() => setVisible((prev) => !prev)}
        className="absolute inset-y-0 right-0 flex w-9 items-center justify-center rounded-lg text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        {visible ? <EyeOff className="size-4" aria-hidden="true" /> : <Eye className="size-4" aria-hidden="true" />}
      </button>
    </div>
  );
}
