import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Search } from "lucide-react";
import { AdminPage } from "./AdminPage";
import { api } from "./api";
import { Chat } from "./Chat";
import { LoginPage } from "./LoginForm";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import "./style.css";

type Page = "home" | "login" | "chat" | "admin";

type AuthUser = {
  email: string;
  isAdmin: boolean;
};

function getInitialPage(): Page {
  const path = window.location.pathname;
  if (path === "/login") return "login";
  if (path === "/admin") return "admin";
  if (path === "/chat") return "chat";
  return "home";
}

function pageToPath(page: Page): string {
  if (page === "home") return "/";
  return `/${page}`;
}

function App() {
  const [user, setUser] = useState<AuthUser | null | undefined>(undefined);
  const [page, setPage] = useState<Page>(getInitialPage);
  const [query, setQuery] = useState("");
  const [showIntro, setShowIntro] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    api<{ email: string; is_admin?: boolean }>("/me").then(
      (me) => setUser({ email: me.email, isAdmin: Boolean(me.is_admin) }),
      () => setUser(null)
    );
    api("/visit", {}).catch(() => { });
  }, []);

  useEffect(() => {
    function handlePopState() {
      setPage(getInitialPage());
    }
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  const navigate = useCallback((nextPage: Page, replace = false) => {
    const nextPath = pageToPath(nextPage);
    if (window.location.pathname !== nextPath) {
      if (replace) {
        window.history.replaceState(null, "", nextPath);
      } else {
        window.history.pushState(null, "", nextPath);
      }
    }
    setPage(nextPage);
  }, []);

  const handleLoginSuccess = useCallback(
    (loggedInEmail: string, isAdmin = false) => {
      setUser({ email: loggedInEmail, isAdmin });
      navigate(isAdmin ? "admin" : "chat", true);
    },
    [navigate]
  );

  const handleUnauthorized = useCallback(() => {
    setUser(null);
    navigate("login", true);
  }, [navigate]);

  const handleLogoutToHome = useCallback(() => {
    setUser(null);
    navigate("home", true);
  }, [navigate]);

  async function handleHomeLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    try {
      await api("/logout", {});
      handleLogoutToHome();
    } catch {
      // 로그아웃 요청 실패 시 현재 상태 유지
    } finally {
      setLoggingOut(false);
    }
  }

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim()) return;
    navigate(user ? "chat" : "login");
  }

  if (user === undefined) {
    return (
      <div className="flex min-h-svh items-center justify-center bg-background p-6">
        <p role="status" className="text-sm text-muted-foreground">
          로그인 상태 확인 중…
        </p>
      </div>
    );
  }

  if (page === "login") {
    if (user) {
      if (user.isAdmin) {
        return (
          <AdminPage
            email={user.email}
            onHome={() => navigate("home")}
            onLogout={handleLogoutToHome}
            onUnauthorized={handleUnauthorized}
          />
        );
      }
      return <Chat email={user.email} onLogout={handleLogoutToHome} />;
    }
    return (
      <LoginPage
        onLogin={handleLoginSuccess}
        onBack={() => navigate("home")}
      />
    );
  }

  if (page === "admin") {
    if (!user) {
      return (
        <LoginPage
          onLogin={handleLoginSuccess}
          onBack={() => navigate("home")}
        />
      );
    }
    if (!user.isAdmin) {
      return (
        <div className="flex min-h-svh flex-col items-center justify-center bg-background p-6 text-center">
          <h1 className="text-xl font-semibold">접근 권한이 없습니다</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            관리자 계정으로 로그인해야 관리자 페이지에 접근할 수 있습니다.
          </p>
          <div className="mt-5 flex gap-3">
            <Button
              type="button"
              variant="outline"
              onClick={() => navigate("home")}
            >
              홈으로 이동
            </Button>
            <Button type="button" onClick={() => navigate("chat")}>
              채팅으로 이동
            </Button>
          </div>
        </div>
      );
    }
    return (
      <AdminPage
        email={user.email}
        onHome={() => navigate("home")}
        onLogout={handleLogoutToHome}
        onUnauthorized={handleUnauthorized}
      />
    );
  }

  if (page === "chat") {
    if (!user) {
      return (
        <LoginPage
          onLogin={handleLoginSuccess}
          onBack={() => navigate("home")}
        />
      );
    }
    return <Chat email={user.email} onLogout={handleLogoutToHome} />;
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
        {user ? (
          <>
            {user.isAdmin && (
              <Button
                type="button"
                variant="outline"
                onClick={() => navigate("admin")}
              >
                관리자
              </Button>
            )}
            <Button
              type="button"
              variant="outline"
              onClick={() => navigate("chat")}
            >
              채팅
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={handleHomeLogout}
              disabled={loggingOut}
            >
              {loggingOut ? "로그아웃 중…" : "로그아웃"}
            </Button>
          </>
        ) : (
          <Button
            type="button"
            variant="outline"
            onClick={() => navigate("login")}
          >
            login
          </Button>
        )}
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

          <div className="mb-6 flex flex-wrap items-center justify-center gap-2 text-center">
            <h4 className="m-0 text-sm font-medium sm:text-base">
              Quiz 01. 타이타닉호에 탄 승객은 총 몇 명인가요?
            </h4>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="whitespace-nowrap border-foreground/70 shadow-none"
            >
              정답 확인
            </Button>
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
