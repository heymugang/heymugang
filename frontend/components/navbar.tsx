"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  CircleUserRound,
  Grip,
  Info,
  Mail,
  Menu,
  MessageCircle,
  Moon,
  ShieldCheck,
  Sun,
  UserCog,
} from "lucide-react";
import { CharacterSprite } from "@/components/pixel-sprite";
import { ContactMailDialog } from "@/components/contact-mail-dialog";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";
import { homePath } from "@/lib/home-path";
import { logout } from "@/lib/logout";
import { useAuthStore } from "@/store/auth-store";
import { useThemeStore } from "@/store/theme-store";
import logo from "@/public/images/home/logo.webp";

// PC 상단 텍스트 메뉴. 좁은 화면에서는 홈의 주제별 카드와 앱 런처로 이동합니다.
const NAV_LINKS = [
  { href: "/", label: "홈" },
  { href: "/self-discovery", label: "서비스" },
  { href: "/data", label: "프로젝트" },
] as const;

const DEV_TOOLS = [
  {
    name: "GitHub",
    href: "https://github.com",
    icon: (
      <svg viewBox="0 0 24 24" className="size-5 shrink-0" fill="currentColor" aria-hidden="true">
        <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />
      </svg>
    ),
  },
  {
    name: "Cloudflare",
    href: "https://www.cloudflare.com",
    icon: (
      <svg viewBox="0 0 24 24" className="size-5 shrink-0" fill="none" aria-hidden="true">
        <path
          d="M16.51 16.95H4.19a2.44 2.44 0 0 1-.42-4.85 3.74 3.74 0 0 1 7.12-1.85 4.73 4.73 0 0 1 8.85 1.97 2.4 2.4 0 0 1-3.23 4.73Z"
          fill="#F38020"
        />
        <path
          d="M19.83 12.29a2.38 2.38 0 0 1 2.17 2.37 2.29 2.29 0 0 1-2.29 2.29h-3.2c.24-.88.08-1.92-.52-2.75a3.7 3.7 0 0 1 3.84-1.91Z"
          fill="#FAAE40"
        />
      </svg>
    ),
  },
  {
    name: "Vercel",
    href: "https://vercel.com",
    icon: (
      <svg viewBox="0 0 24 24" className="size-5 shrink-0" fill="currentColor" aria-hidden="true">
        <path d="M12 3 22.5 21h-21L12 3Z" />
      </svg>
    ),
  },
  {
    name: "Neon",
    href: "https://neon.tech",
    icon: (
      <svg viewBox="0 0 24 24" className="size-5 shrink-0" fill="none" aria-hidden="true">
        <path
          d="M4.5 6.2A1.7 1.7 0 0 1 6.2 4.5h11.6a1.7 1.7 0 0 1 1.7 1.7v11.6a1.7 1.7 0 0 1-3.04 1.04l-3.96-5.04v5.7H6.2a1.7 1.7 0 0 1-1.7-1.7V6.2Z"
          stroke="#00C48C"
          strokeWidth="2.1"
          strokeLinejoin="round"
        />
      </svg>
    ),
  },
  {
    name: "Docker",
    href: "https://www.docker.com",
    icon: (
      <svg viewBox="0 0 24 24" className="size-5 shrink-0" fill="#1D63ED" aria-hidden="true">
        <path d="M13.98 11.08h2.12a.19.19 0 0 0 .19-.19V9.01a.19.19 0 0 0-.19-.19h-2.12a.19.19 0 0 0-.19.19v1.88c0 .1.09.19.19.19m-2.95-5.43h2.12a.19.19 0 0 0 .19-.19V3.57a.19.19 0 0 0-.19-.19h-2.12a.19.19 0 0 0-.19.19v1.89c0 .1.09.19.19.19m0 2.71h2.12a.19.19 0 0 0 .19-.19V6.29a.19.19 0 0 0-.19-.19h-2.12a.19.19 0 0 0-.19.19v1.88c0 .1.09.19.19.19m-2.93 0h2.11a.19.19 0 0 0 .19-.19V6.29a.19.19 0 0 0-.19-.19H8.1a.19.19 0 0 0-.19.19v1.88c0 .1.09.19.19.19m-2.96 0h2.12a.19.19 0 0 0 .19-.19V6.29a.19.19 0 0 0-.19-.19H5.14a.19.19 0 0 0-.19.19v1.88c0 .1.09.19.19.19m5.89 2.72h2.12a.19.19 0 0 0 .19-.19V9.01a.19.19 0 0 0-.19-.19h-2.12a.19.19 0 0 0-.19.19v1.88c0 .1.09.19.19.19m-2.93 0h2.11a.19.19 0 0 0 .19-.19V9.01a.19.19 0 0 0-.19-.19H8.1a.19.19 0 0 0-.19.19v1.88c0 .1.09.19.19.19m-2.96 0h2.12a.19.19 0 0 0 .19-.19V9.01a.19.19 0 0 0-.19-.19H5.14a.19.19 0 0 0-.19.19v1.88c0 .1.09.19.19.19m-2.96 0h2.11a.19.19 0 0 0 .19-.19V9.01a.19.19 0 0 0-.19-.19H2.18a.19.19 0 0 0-.19.19v1.88c0 .1.09.19.19.19m21.52-.23c-.51-.34-1.69-.46-2.6-.29-.11-.85-.59-1.59-1.45-2.25l-.49-.33-.33.49c-.43.65-.56 1.72-.09 2.53-.3.16-.89.38-1.66.37H.7l-.06.35c-.15.97-.02 3.85 1.88 5.95 1.45 1.6 3.63 2.41 6.46 2.41 6.14 0 10.69-2.83 12.83-7.97.84.02 2.66 0 3.59-1.78.06-.11.2-.43.25-.55l-.47-.32Z" />
      </svg>
    ),
  },
  {
    name: "Kubernetes",
    href: "https://kubernetes.io",
    icon: (
      <svg viewBox="0 0 24 24" className="size-5 shrink-0" fill="none" aria-hidden="true">
        <path
          d="M12 2.2 19.6 5.8l1.9 8.2-5.3 6.6H7.8L2.5 14l1.9-8.2L12 2.2Z"
          fill="#326CE5"
        />
        <circle cx="12" cy="12" r="3.1" stroke="#FFFFFF" strokeWidth="1.4" />
        <path
          d="M12 6.2v2.7m0 6.2v2.7M6.8 9.2l2.3 1.3m5.8 3.3 2.3 1.3M6.8 14.8l2.3-1.3m5.8-3.3 2.3-1.3"
          stroke="#FFFFFF"
          strokeWidth="1.3"
          strokeLinecap="round"
        />
      </svg>
    ),
  },
  {
    name: "AWS",
    href: "https://aws.amazon.com",
    icon: (
      <svg viewBox="0 0 24 24" className="size-5 shrink-0" fill="none" aria-hidden="true">
        <text
          x="12"
          y="12.5"
          textAnchor="middle"
          fontSize="8.5"
          fontWeight="700"
          fill="currentColor"
          fontFamily="sans-serif"
        >
          aws
        </text>
        <path
          d="M4.2 15.8c4.4 3.2 10.8 3.2 15.1.3"
          stroke="#FF9900"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
        <path
          d="m17.9 15 2.1.3-.6 2"
          stroke="#FF9900"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    ),
  },
  {
    name: "Supabase",
    href: "https://supabase.com",
    icon: (
      <svg viewBox="0 0 24 24" className="size-5 shrink-0" fill="none" aria-hidden="true">
        <path
          d="M13.3 21.1a.9.9 0 0 1-1.6-.56V13.5h7.18c.8 0 1.25.92.75 1.54L13.3 21.1Z"
          fill="#3ECF8E"
        />
        <path
          d="M10.7 2.9a.9.9 0 0 1 1.6.56v7.04H5.12c-.8 0-1.25-.92-.75-1.54L10.7 2.9Z"
          fill="#24B47E"
        />
      </svg>
    ),
  },
  {
    name: "Next.js",
    href: "https://nextjs.org/",
    icon: (
      <svg viewBox="0 0 24 24" className="size-5 shrink-0" fill="currentColor" aria-hidden="true">
        <path d="M18.665 21.978C16.758 23.255 14.465 24 12 24 5.377 24 0 18.623 0 12S5.377 0 12 0s12 5.377 12 12c0 3.583-1.574 6.801-4.067 9.001L9.219 7.2H7.2v9.596h1.615V9.251l9.85 12.727Zm-3.332-8.533 1.6 2.061V7.2h-1.6v6.245Z" />
      </svg>
    ),
  },
] as const;

const SNS_LINKS = [
  {
    name: "Instagram",
    href: "https://www.instagram.com/heymugang/",
    icon: (
      <svg viewBox="0 0 24 24" className="size-5" fill="none" aria-hidden="true">
        <rect
          x="2"
          y="2"
          width="20"
          height="20"
          rx="5"
          stroke="currentColor"
          strokeWidth="1.8"
        />
        <circle
          cx="12"
          cy="12"
          r="4.5"
          stroke="currentColor"
          strokeWidth="1.8"
        />
        <circle cx="17.5" cy="6.5" r="1.2" fill="currentColor" />
      </svg>
    ),
  },
  {
    name: "X",
    href: "https://x.com/heymugang",
    icon: (
      <svg viewBox="0 0 24 24" className="size-5" fill="currentColor" aria-hidden="true">
        <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
      </svg>
    ),
  },
  {
    name: "YouTube",
    href: "https://www.youtube.com/@heymugang",
    icon: (
      <svg
        viewBox="0 0 24 24"
        className="size-5"
        fill="currentColor"
        fillRule="evenodd"
        clipRule="evenodd"
        aria-hidden="true"
      >
        <path d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z" />
      </svg>
    ),
  },
] as const;

export function Navbar() {
  const pathname = usePathname();
  const user = useAuthStore((state) => state.user);
  const { logoutToHome } = useAuthNavigation();
  const [loggingOut, setLoggingOut] = useState(false);

  const darkMode = useThemeStore((state) => state.darkMode);
  const toggleDarkMode = useThemeStore((state) => state.toggleDarkMode);
  const themeLabel = darkMode ? "라이트 모드로 전환" : "다크 모드로 전환";

  useEffect(() => {
    void useThemeStore.persist.rehydrate();
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
  }, [darkMode]);

  const [menuOpen, setMenuOpen] = useState(false);
  const [launcherOpen, setLauncherOpen] = useState(false);
  const [showIntro, setShowIntro] = useState(false);
  const [contactOpen, setContactOpen] = useState(false);
  const [lastPathname, setLastPathname] = useState(pathname);
  const menuRef = useRef<HTMLDivElement>(null);
  const launcherRef = useRef<HTMLDivElement>(null);

  // Close the menu, launcher and intro panel whenever the route changes.
  if (lastPathname !== pathname) {
    setLastPathname(pathname);
    setMenuOpen(false);
    setLauncherOpen(false);
    setShowIntro(false);
  }

  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    try {
      await logout();
      logoutToHome();
    } catch {
      // 로그아웃 요청 실패 시 현재 상태 유지
    } finally {
      setLoggingOut(false);
    }
  }

  useEffect(() => {
    if (!menuOpen && !launcherOpen && !showIntro) return;
    function handlePointerDown(event: MouseEvent) {
      const target = event.target as Node;
      if (menuOpen && menuRef.current && !menuRef.current.contains(target)) {
        setMenuOpen(false);
      }
      if (launcherOpen && launcherRef.current && !launcherRef.current.contains(target)) {
        setLauncherOpen(false);
      }
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setMenuOpen(false);
        setLauncherOpen(false);
        setShowIntro(false);
      }
    }
    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [menuOpen, launcherOpen, showIntro]);

  const tileClass =
    "group flex rounded-xl font-medium text-foreground transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 disabled:pointer-events-none disabled:opacity-50 aria-[current=page]:bg-muted data-[active=true]:bg-muted";
  const tileLayoutClass = {
    tile: "flex-col items-center gap-1.5 px-1 py-3 text-xs",
    row: "w-full flex-row items-center gap-3 px-3 py-2.5 text-sm",
  } as const;
  const tileLabelClass = {
    tile: "line-clamp-2 w-full text-center break-keep",
    row: "truncate text-left",
  } as const;
  const emojiClass = "text-xl leading-none";
  const tileIconClass =
    "flex size-11 items-center justify-center rounded-full border border-border bg-background text-foreground transition-transform duration-200 group-hover:scale-110 dark:bg-input/30 [&_svg]:size-5";

  function launcherLink(
    href: string,
    label: string,
    icon: ReactNode,
    layout: "tile" | "row" = "tile",
  ) {
    return (
      <Link
        key={href}
        href={href}
        aria-current={pathname === href ? "page" : undefined}
        onClick={() => setLauncherOpen(false)}
        className={`${tileClass} ${tileLayoutClass[layout]}`}
      >
        <span aria-hidden="true" className={tileIconClass}>
          {icon}
        </span>
        <span className={tileLabelClass[layout]}>{label}</span>
      </Link>
    );
  }

  function launcherButton(
    key: string,
    label: string,
    icon: ReactNode,
    onClick: () => void,
    options: { pressed?: boolean; disabled?: boolean; layout?: "tile" | "row" } = {},
  ) {
    const layout = options.layout ?? "tile";
    return (
      <button
        key={key}
        type="button"
        data-active={options.pressed ? "true" : undefined}
        disabled={options.disabled}
        onClick={onClick}
        className={`${tileClass} ${tileLayoutClass[layout]}`}
      >
        <span aria-hidden="true" className={tileIconClass}>
          {icon}
        </span>
        <span className={tileLabelClass[layout]}>{label}</span>
      </button>
    );
  }

  function navLink(href: string, label: string) {
    return (
      <Link
        key={href}
        href={href}
        aria-current={pathname === href ? "page" : undefined}
        className="relative hidden rounded-md px-3 py-1.5 text-sm font-semibold outline-none after:absolute after:inset-x-2 after:-bottom-0.5 after:h-1 after:rounded-full hover:after:bg-[#e79ad6]/50 focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current=page]:after:bg-[#e79ad6] md:block"
      >
        {label}
      </Link>
    );
  }

  return (
    <header className="sticky top-0 z-50 flex items-center justify-between gap-3 bg-background/95 px-4 py-4 backdrop-blur-xs sm:px-6">
      <div className="flex items-center gap-2 sm:gap-3">
        <div ref={menuRef} className="relative">
          <button
            type="button"
            aria-label="메뉴"
            aria-expanded={menuOpen}
            aria-controls="hamburger-menu-panel"
            onClick={() => setMenuOpen((prev) => !prev)}
            className={`flex size-10 items-center justify-center rounded-full transition-colors ${
              menuOpen ? "bg-muted" : "bg-background/80 hover:bg-muted"
            }`}
          >
            <Menu className="size-5 text-foreground" strokeWidth={1.75} aria-hidden="true" />
          </button>

          {menuOpen && (
            <div
              id="hamburger-menu-panel"
              role="region"
              aria-label="사이드 메뉴"
              className="absolute top-full left-0 mt-3 w-80 max-w-[calc(100vw-3rem)] rounded-2xl border border-border bg-card shadow-xl"
            >
              <div
                aria-hidden="true"
                className="absolute -top-2 left-3.5 size-3.5 rotate-45 border-t border-l border-border bg-card"
              />
              <div className="flex min-h-80 max-h-[70vh] flex-col">
                <div className="flex-1 overflow-y-auto p-4">
                  <p className="mb-2 px-2.5 text-xs font-medium text-muted-foreground">
                    개발 도구
                  </p>
                  <nav aria-label="개발 도구" className="flex flex-col gap-0.5">
                    {DEV_TOOLS.map((tool) => (
                      <a
                        key={tool.name}
                        href={tool.href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm font-medium text-foreground transition-colors hover:bg-muted"
                      >
                        {tool.icon}
                        <span>{tool.name}</span>
                      </a>
                    ))}
                  </nav>
                </div>
                <div className="mt-auto shrink-0 px-5 pb-4">
                  <Separator className="mb-4" />
                  <nav
                    aria-label="SNS 링크"
                    className="flex flex-col items-center gap-3"
                  >
                    {SNS_LINKS.map((item) => (
                      <a
                        key={item.name}
                        href={item.href}
                        target="_blank"
                        rel="noopener noreferrer"
                        title={item.name}
                        aria-label={item.name}
                        className="group relative flex size-9 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
                      >
                        {item.icon}
                        <span
                          role="tooltip"
                          className="pointer-events-none absolute left-full ml-2 rounded-md border border-border bg-popover px-2 py-1 text-xs font-medium whitespace-nowrap text-popover-foreground opacity-0 shadow-sm transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100"
                        >
                          {item.name}
                        </span>
                      </a>
                    ))}
                    <button
                      type="button"
                      title="이메일 문의"
                      aria-label="이메일 문의"
                      aria-haspopup="dialog"
                      onClick={() => {
                        setMenuOpen(false);
                        setContactOpen(true);
                      }}
                      className="group relative flex size-9 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
                    >
                      <Mail className="size-5" strokeWidth={1.8} aria-hidden="true" />
                      <span
                        role="tooltip"
                        className="pointer-events-none absolute left-full ml-2 rounded-md border border-border bg-popover px-2 py-1 text-xs font-medium whitespace-nowrap text-popover-foreground opacity-0 shadow-sm transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100"
                      >
                        이메일 문의
                      </span>
                    </button>
                  </nav>
                </div>
              </div>
            </div>
          )}
        </div>
        <Link
          href="/"
          aria-label="heymugang 홈"
          className="rounded-md outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <Image
            src={logo}
            alt=""
            sizes="136px"
            loading="eager"
            className="h-auto w-24 drop-shadow-[0_0_1.5px_#5b2f86] sm:w-34 dark:drop-shadow-none"
          />
        </Link>
      </div>

      <nav aria-label="주 메뉴" className="flex flex-wrap items-center justify-end gap-2 sm:gap-3">
        {NAV_LINKS.map((item) => navLink(item.href, item.label))}
        {user === null && navLink("/login", "로그인")}
        {pathname !== "/" && (
          <Button asChild variant="outline" className="md:hidden">
            <Link href="/">홈</Link>
          </Button>
        )}
        {user && user.role !== "guest" && (
          <Button asChild variant="outline" aria-label="마이페이지" title="마이페이지">
            <Link href="/account" aria-current={pathname === "/account" ? "page" : undefined}>
              <CircleUserRound aria-hidden="true" />
              <span className="hidden sm:inline">마이페이지</span>
            </Link>
          </Button>
        )}
        <div ref={launcherRef} className="relative">
          <Button
            type="button"
            variant="outline"
            size="icon"
            aria-label="앱 런처"
            title="앱 런처"
            aria-haspopup="true"
            aria-expanded={launcherOpen}
            aria-controls="app-launcher-panel"
            onClick={() => setLauncherOpen((prev) => !prev)}
          >
            <Grip aria-hidden="true" />
          </Button>

          {launcherOpen && (
            <div
              id="app-launcher-panel"
              role="region"
              aria-label="앱 런처"
              className="absolute top-full right-0 mt-3 w-72 max-w-[calc(100vw-3rem)] rounded-2xl border border-border bg-card shadow-lg animate-in fade-in-0 zoom-in-95 slide-in-from-top-1 duration-150"
            >
              <div
                aria-hidden="true"
                className="absolute -top-2 right-[9px] size-3.5 rotate-45 border-t border-l border-border bg-card"
              />
              <nav aria-label="주 메뉴" className="relative p-3">
                {user !== undefined && (
                  <>
                    {user && (
                      <div className="flex items-center gap-3 px-3 py-2">
                        {user.character_key && <CharacterSprite character={user.character_key} className="size-9" />}
                        <span className="truncate text-sm font-semibold">{user.display_name}</span>
                      </div>
                    )}
                    {user
                      ? launcherButton(
                          "logout",
                          loggingOut ? "로그아웃 중…" : user.role === "guest" ? "게스트 종료" : "로그아웃",
                          <span className={emojiClass}>🔓</span>,
                          () => void handleLogout(),
                          { disabled: loggingOut, layout: "row" },
                        )
                      : launcherLink(
                          "/login",
                          "로그인",
                          <span className={emojiClass}>🔐</span>,
                          "row",
                        )}
                    <Separator className="my-2" />
                  </>
                )}
                <div className="grid grid-cols-3 gap-1">
                  {launcherLink("/feature", "피처작업", <span className={emojiClass}>🧩</span>)}
                  {launcherLink("/saju", "만수도령의 사주방", <span className={emojiClass}>☯︎</span>)}
                  {launcherButton(
                    "intro",
                    "서비스 소개",
                    <Info />,
                    () => {
                      setShowIntro((prev) => !prev);
                      setLauncherOpen(false);
                    },
                    { pressed: showIntro },
                  )}
                  {user && launcherLink("/chat", "채팅", <MessageCircle />)}
                  {user && user.role !== "guest" && launcherLink("/account", "마이페이지", <UserCog />)}
                  {user?.is_admin && launcherLink(homePath(user.role), "관리자", <ShieldCheck />)}
                </div>
              </nav>
            </div>
          )}
        </div>
        <Button
          type="button"
          variant="outline"
          size="icon"
          aria-label={themeLabel}
          title={themeLabel}
          onClick={toggleDarkMode}
        >
          {darkMode ? <Sun aria-hidden="true" /> : <Moon aria-hidden="true" />}
        </Button>
      </nav>

      {showIntro && (
        <section
          aria-label="서비스 소개"
          className="fixed top-18 right-6 z-40 w-[calc(100vw-3rem)] max-w-md rounded-xl border border-border bg-card p-5 text-sm text-card-foreground shadow-lg"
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

      <ContactMailDialog open={contactOpen} onOpenChange={setContactOpen} />
    </header>
  );
}
