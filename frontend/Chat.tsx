import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { api, ApiError } from "./api";

type Message = { role: "나" | "헤이무강" | "오류"; text: string };

export function Chat({ email, onLogout }: { email: string; onLogout: () => void }) {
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
        onLogout();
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
      onLogout();
    } catch (error) {
      setLogoutError(error instanceof Error ? error.message : "로그아웃 오류");
    } finally {
      setLoggingOut(false);
    }
  }

  return (
    <main className="chat">
      <header>
        <h1>헤이무강</h1>
        <div className="account">
          <span>{email}</span>
          <button type="button" onClick={logout} disabled={pending || loggingOut}>
            {loggingOut ? "로그아웃 중…" : "로그아웃"}
          </button>
        </div>
        {logoutError && <p role="alert">{logoutError}</p>}
      </header>
      <section ref={log} role="log" aria-label="대화 기록">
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
            className={message.role === "나" ? "question" : ""}
          >
            {message.role !== "나" && <strong>{message.role}</strong>}
            <div>{message.text}</div>
          </article>
        ))}
        {pending && <p>헤이무강가 답변을 준비하고 있습니다.</p>}
      </section>
      <form onSubmit={send}>
        <label htmlFor="question">질문</label>
        <input id="question" placeholder="질문을 입력하세요." value={question}
          onChange={(event) => setQuestion(event.target.value)} required />
        <button type="submit" disabled={pending || loggingOut}>보내기</button>
      </form>
    </main>
  );
}
