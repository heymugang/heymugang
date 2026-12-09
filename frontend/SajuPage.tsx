import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const selectClass = "h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm text-foreground";
const fieldLayout = { display: "grid", minWidth: 0, rowGap: 8 } as const;

export function SajuPage() {
  const [submitted, setSubmitted] = useState(false);
  const [birthTimeUnknown, setBirthTimeUnknown] = useState(false);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitted(true);
  }

  return (
    <main className="flex-1 px-4 py-6 sm:px-6">
      <Card className="mx-auto w-full max-w-xl p-5 sm:p-6">
        <h1 className="text-xl font-semibold">사주풀이</h1>
        <form onSubmit={handleSubmit} onChange={() => setSubmitted(false)} className="grid gap-5">
          <div style={fieldLayout}>
            <Label htmlFor="saju-name">이름</Label>
            <Input id="saju-name" name="name" autoComplete="name" className="h-9" required />
          </div>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
              columnGap: 16,
              rowGap: 20,
              alignItems: "start",
            }}
          >
            <div style={fieldLayout}>
              <Label htmlFor="saju-birth-date">생년월일</Label>
              <Input id="saju-birth-date" name="birthDate" type="date" className="h-9" required />
            </div>
            <div style={fieldLayout}>
              <Label htmlFor="saju-birth-time">태어난 시간</Label>
              <div className="flex items-center gap-3">
                <Input
                  id="saju-birth-time"
                  name="birthTime"
                  type="time"
                  disabled={birthTimeUnknown}
                  required={!birthTimeUnknown}
                  className="h-9 flex-1"
                />
                <Label htmlFor="saju-birth-time-unknown" className="shrink-0 whitespace-nowrap">
                  <input
                    id="saju-birth-time-unknown"
                    name="birthTimeUnknown"
                    type="checkbox"
                    checked={birthTimeUnknown}
                    onChange={(event) => setBirthTimeUnknown(event.target.checked)}
                    className="size-4 accent-primary"
                  />
                  모름
                </Label>
              </div>
            </div>
            <div style={fieldLayout}>
              <Label htmlFor="saju-calendar">양력/음력</Label>
              <select id="saju-calendar" name="calendar" className={selectClass}>
                <option value="solar">양력</option>
                <option value="lunar">음력</option>
              </select>
            </div>
            <div style={fieldLayout}>
              <Label htmlFor="saju-gender">성별</Label>
              <select id="saju-gender" name="gender" className={selectClass} defaultValue="" required>
                <option value="" disabled>선택</option>
                <option value="female">여성</option>
                <option value="male">남성</option>
              </select>
            </div>
          </div>
          <Button type="submit">사주풀이 결과 보기</Button>
          {submitted && (
            <p role="status" className="text-sm text-muted-foreground">
              사주풀이 결과 기능은 준비 중입니다.
            </p>
          )}
        </form>
      </Card>
    </main>
  );
}
