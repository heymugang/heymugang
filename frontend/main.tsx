import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Search } from "lucide-react";
import { api } from "./api";
import { Chat } from "./Chat";
import { LoginPage } from "./LoginForm";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import "./style.css";

type Page = "home" | "login";

function getInitialPage(): Page {
  return window.location.pathname === "/login" ? "login" : "home";
}

function App() {
  const [email, setEmail] = useState<string | null | undefined>(undefined);
  const [page, setPage] = useState<Page>(getInitialPage);
  const [query, setQuery] = useState("");
  const [showIntro, setShowIntro] = useState(false);

  useEffect(() => {
    api<{ email: string }>("/me").then(
      (user) => setEmail(user.email),
      () => setEmail(null)
    );
  }, []);

  useEffect(() => {
    function handlePopState() {
      setPage(getInitialPage());
    }
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  function navigate(nextPage: Page) {
    const nextPath = nextPage === "login" ? "/login" : "/";
    if (window.location.pathname !== nextPath) {
      window.history.pushState(null, "", nextPath);
    }
    setPage(nextPage);
  }

  function handleLoginSuccess(loggedInEmail: string) {
    if (window.location.pathname !== "/") {
      window.history.replaceState(null, "", "/");
    }
    setPage("home");
    setEmail(loggedInEmail);
  }

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim()) return;
    navigate("login");
  }

  if (email === undefined) {
    return (
      <div className="flex min-h-svh items-center justify-center bg-background p-6">
        <p role="status" className="text-sm text-muted-foreground">
          로그인 상태 확인 중…
        </p>
      </div>
    );
  }

  if (email) {
    return (
      <Chat
        email={email}
        onLogout={() => {
          setEmail(null);
          navigate("home");
        }}
      />
    );
  }

  if (page === "login") {
    return (
      <LoginPage
        onLogin={handleLoginSuccess}
        onBack={() => navigate("home")}
      />
    );
  }

  return (
    <div className="flex min-h-svh flex-col bg-background text-foreground">
      <header className="flex items-center justify-end gap-3 px-6 py-4">
        <Button
          type="button"
          variant="outline"
          onClick={() => setShowIntro((prev) => !prev)}
        >
          서비스 소개
        </Button>
        <Button
          type="button"
          variant="outline"
          onClick={() => navigate("login")}
        >
          login
        </Button>
      </header>

      <main className="flex flex-1 flex-col items-center justify-center px-6 pb-24">
        <div className="flex w-full max-w-xl flex-col items-center">
          <div
            aria-label="대표 이미지 자리표시자"
            className="mb-6 flex aspect-[16/10] w-64 items-center justify-center overflow-hidden rounded-sm border border-foreground/70 bg-background sm:w-72"
          >
            <svg
              viewBox="0 0 288 180"
              className="h-full w-full text-foreground/60"
              aria-hidden="true"
            >
              <line
                x1="0"
                y1="0"
                x2="288"
                y2="180"
                stroke="currentColor"
                strokeWidth="1.25"
              />
              <line
                x1="288"
                y1="0"
                x2="0"
                y2="180"
                stroke="currentColor"
                strokeWidth="1.25"
              />
            </svg>
          </div>

          <h1 className="mb-7 text-3xl font-bold italic tracking-tight sm:text-4xl">
            heymugang
          </h1>

          <form onSubmit={handleSearchSubmit} className="w-full">
            <div className="relative flex items-center">
              <Search
                className="pointer-events-none absolute left-4 size-4 text-muted-foreground"
                aria-hidden="true"
              />
              <Input
                type="search"
                aria-label="search"
                placeholder="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                className="h-12 rounded-xl border-foreground/70 pl-10 pr-4 text-base shadow-none"
              />
            </div>
          </form>

          {showIntro && (
            <section
              aria-label="서비스 소개"
              className="mt-6 w-full rounded-xl border border-border bg-card p-5 text-sm text-card-foreground shadow-sm"
            >
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h2 className="font-semibold">헤이무강 (heymugang)</h2>
                  <p className="mt-1 text-muted-foreground">
                    나라의 수도, 통화, 태양계 행성 순서 등을 질문하면 바로 답해주는 서비스입니다.
                    로그인 후 대화를 시작해 보세요.
                  </p>
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setShowIntro(false)}
                >
                  닫기
                </Button>
              </div>
            </section>
          )}
        </div>
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
