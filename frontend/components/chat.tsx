"use client";

import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";

type Message = { role: "나" | "헤이무강" | "오류"; text: string };

const chatButtonClass = "h-auto border border-input px-3 py-2 text-base font-normal";

export function Chat({ displayName }: { displayName: string }) {
  const { logoutToHome } = useAuthNavigation();
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [pending, setPending] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  const log = useRef<HTMLElement>(null);

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [messages, pending]);

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = question.trim();
    if (!text || pending || loggingOut) return;
    setQuestion("");
    setPending(true);
    setMessages((items) => [...items, { role: "나", text }]);
    try {
      const { answer } = await api<{ answer: string }>("/chat", { question: text });
      setMessages((items) => [...items, { role: "헤이무강", text: answer }]);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        logoutToHome();
        return;
      }
      setMessages((items) => [...items, {
        role: "오류", text: error instanceof Error ? error.message : "응답 오류",
      }]);
    } finally {
      setPending(false);
    }
  }

  async function logout() {
    setLoggingOut(true);
    setLogoutError("");
    try {
      await api("/logout", {});
      logoutToHome();
    } catch (error) {
      setLogoutError(error instanceof Error ? error.message : "로그아웃 오류");
    } finally {
      setLoggingOut(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-0 w-full max-w-[760px] flex-1 flex-col p-3">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b pb-3">
        <h1 className="text-2xl">헤이무강</h1>
        <div className="flex items-center gap-2.5 text-[0.9rem]">
          <span>{displayName}</span>
          <Button
            type="button"
            variant="secondary"
            className={chatButtonClass}
            onClick={logout}
            disabled={pending || loggingOut}
          >
            {loggingOut ? "로그아웃 중…" : "로그아웃"}
          </Button>
        </div>
        {logoutError && (
          <p role="alert" className="w-full text-[0.9rem] text-destructive">
            {logoutError}
          </p>
        )}
      </header>
      <section
        ref={log}
        role="log"
        aria-label="대화 기록"
        className="min-h-0 flex-1 overflow-y-auto py-3 wrap-anywhere"
      >
        {messages.length === 0 && (
          <div>
            <p>나라의 수도나 통화, 태양계 행성의 순서를 물어보세요.</p>
            <ul>
              <li>한국의 수도는 어디야?</li>
              <li>영국의 통화는 뭐야?</li>
              <li>지구는 몇 번째 행성인가?</li>
            </ul>
          </div>
        )}
        {messages.map((message, index) => (
          <article
            key={index}
            aria-label={message.role === "나" ? "내 질문" : message.role}
            className={cn(
              "mb-6 whitespace-pre-wrap leading-[1.6]",
              message.role === "나" &&
                "mt-6 mb-3 ml-auto w-fit max-w-[80%] rounded-xl bg-muted px-3 py-2"
            )}
          >
            {message.role !== "나" && <strong>{message.role}</strong>}
            <div>{message.text}</div>
          </article>
        ))}
        {pending && <p>헤이무강가 답변을 준비하고 있습니다.</p>}
      </section>
      <form onSubmit={send} className="flex items-center gap-2 border-t pt-2">
        <Label htmlFor="question" className="text-base font-normal">질문</Label>
        <Input
          id="question"
          maxLength={500}
          placeholder="질문을 입력하세요."
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          required
          className="h-auto min-w-0 flex-1 px-2.5 py-2 text-base md:text-base"
        />
        <Button
          type="submit"
          variant="secondary"
          className={chatButtonClass}
          disabled={pending || loggingOut}
        >
          보내기
        </Button>
      </form>
    </main>
  );
}
