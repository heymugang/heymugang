import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { ArrowLeft, Search } from "lucide-react";
import { AdminPage } from "./AdminPage";
import { api } from "./api";
import { Chat } from "./Chat";
import { LoginPage } from "./LoginForm";
import { Navbar } from "./Navbar";
import type { AuthUser, Page } from "./Navbar";
import { SajuPage } from "./SajuPage";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import "./style.css";
import { TitanicContent } from "./TitanicContent";

function getInitialPage(): Page {
  const path = window.location.pathname;
  if (path === "/login") return "login";
  if (path === "/admin") return "admin";
  if (path === "/chat") return "chat";
  if (path === "/titanic") return "titanic";
  if (path === "/saju") return "saju";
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
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    api<{ email: string; is_admin?: boolean }>("/me").then(
      (me) => setUser({ email: me.email, isAdmin: Boolean(me.is_admin) }),
      () => setUser(null)
    );
    api("/visit", {}).catch(() => {});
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

  async function handleNavbarLogout() {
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

  function renderPageContent() {
    if (page === "saju") return <SajuPage />;

    if (user === undefined) {
      return (
        <div className="flex flex-1 items-center justify-center bg-background p-6">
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
          <div className="flex flex-1 flex-col items-center justify-center bg-background p-6 text-center">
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

    if (page === "titanic") {
      return (
        <div className="flex-1 bg-background p-6 text-foreground">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => navigate("home")}
          >
            <ArrowLeft aria-hidden="true" />
            메인으로
          </Button>
          <section aria-label="타이타닉 대표 이미지" className="mx-auto mt-6 max-w-6xl">
            <img
              src={`${import.meta.env.BASE_URL}titanic-hero.jpg`}
              alt="노을이 비치는 바다 위의 타이타닉호"
              className="block h-auto w-full"
            />
          </section>
          <TitanicContent />
        </div>
      );
    }

    return (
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
        </div>
      </main>
    );
  }

  return (
    <div
      className={`flex flex-col bg-background text-foreground ${
        page === "chat" && user ? "h-dvh" : "min-h-svh"
      }`}
    >
      <Navbar
        currentPage={page}
        user={user}
        loggingOut={loggingOut}
        onNavigate={(nextPage) => navigate(nextPage)}
        onLogout={handleNavbarLogout}
      />
      <div className="flex min-h-0 flex-1 flex-col">{renderPageContent()}</div>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
