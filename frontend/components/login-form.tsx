"use client"

import { useState } from "react"
import type { FormEvent } from "react"
import { ShieldCheck } from "lucide-react"

import { api } from "@/lib/api"
import { cn } from "@/lib/utils"
import type { AuthUser } from "@/store/auth-store"
import { PasswordInput } from "@/components/password-input"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
  FieldSeparator,
} from "@/components/ui/field"
import { Input } from "@/components/ui/input"

// 첫 비밀번호는 초대 메일로만 정하고, 재설정은 최고관리자가 회원 관리에서 합니다(별도 화면 없음).
const HELP_MESSAGES = {
  first: "최고관리자가 보낸 초대 메일의 '내 비밀번호 설정하기' 링크에서 첫 비밀번호를 정해 주세요. 링크가 만료되었다면 새 초대 메일을 요청해 주세요.",
  password: "최고관리자에게 비밀번호 재설정을 요청해 주세요. 받은 임시 비밀번호로 로그인하면 새 비밀번호를 정할 수 있습니다.",
}
const SEPARATOR_CLASS = "my-1 *:data-[slot=field-separator-content]:bg-card"

type HelpTopic = keyof typeof HELP_MESSAGES

type LoginFormProps = React.ComponentProps<"div"> & {
  onLogin?: (user: AuthUser) => void
  onGuest?: () => void
}

export function LoginForm({
  className,
  onLogin,
  onGuest,
  ...props
}: LoginFormProps) {
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [pending, setPending] = useState(false)
  const [error, setError] = useState("")
  const [guestPending, setGuestPending] = useState(false)
  const [googlePending, setGooglePending] = useState(false)
  const [helpTopic, setHelpTopic] = useState<HelpTopic | null>(null)
  const busy = pending || guestPending || googlePending

  // 멤버십 로그인: 백엔드가 만든 Google 로그인 주소로 이동합니다. 돌아온 뒤 처리는 /auth/callback 이 합니다.
  async function handleGoogle() {
    if (busy) return
    setGooglePending(true)
    setError("")
    try {
      const { authorization_url } = await api<{ authorization_url: string }>("/auth/google/start", {})
      window.location.assign(authorization_url)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Google 로그인을 시작하지 못했습니다.")
      setGooglePending(false)
    }
  }

  // 게스트로 시작하기: 백엔드가 HttpOnly 게스트 세션 쿠키를 발급합니다(관리자 기능은 사용할 수 없음).
  async function handleGuest() {
    if (busy) return
    setGuestPending(true)
    setError("")
    try {
      await api<{ role: "guest" }>("/auth/guest", {})
      onGuest?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : "게스트로 시작하지 못했습니다.")
    } finally {
      setGuestPending(false)
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmedEmail = email.trim()
    if (!trimmedEmail || !password || busy) return
    setPending(true)
    setError("")
    try {
      onLogin?.(await api<AuthUser>("/login", { email: trimmedEmail, password }))
    } catch (err) {
      setError(err instanceof Error ? err.message : "로그인 오류")
    } finally {
      setPending(false)
    }
  }

  function toggleHelp(topic: HelpTopic) {
    setHelpTopic((prev) => (prev === topic ? null : topic))
  }

  return (
    <div className={cn("flex flex-col gap-6", className)} {...props}>
      <Card className="p-0">
        <CardContent className="p-6 break-keep md:p-8">
          <form onSubmit={handleSubmit}>
            <FieldGroup>
              <h1 className="text-center text-2xl font-bold">멤버십 로그인</h1>
              {error && (
                <p role="alert" className="text-center text-sm text-destructive">
                  {error}
                </p>
              )}

              <Field>
                <Button type="button" size="lg" onClick={() => void handleGoogle()} disabled={busy}>
                  {googlePending ? "Google로 이동하는 중…" : "멤버십"}
                </Button>
                <FieldDescription className="text-center text-xs">
                  멤버십 승인을 받은 Google 계정으로 로그인합니다.
                </FieldDescription>
              </Field>

              <FieldSeparator className={SEPARATOR_CLASS}>이메일 로그인</FieldSeparator>
              <Field>
                <FieldLabel htmlFor="email">이메일</FieldLabel>
                <Input
                  id="email"
                  type="email"
                  autoComplete="email"
                  placeholder="m@example.com"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                />
              </Field>
              <Field>
                <FieldLabel htmlFor="password">비밀번호</FieldLabel>
                <PasswordInput
                  id="password"
                  label="비밀번호"
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                />
              </Field>
              <Button type="submit" size="lg" variant="secondary" disabled={busy}>
                {pending ? "로그인 중…" : "로그인"}
              </Button>
              <div className="grid gap-2">
                <div className="flex flex-wrap justify-between gap-x-4 gap-y-1">
                  <Button
                    type="button"
                    variant="link"
                    className="h-auto p-0 text-xs"
                    aria-expanded={helpTopic === "first"}
                    onClick={() => toggleHelp("first")}
                  >
                    처음 오셨나요? 첫 로그인 설정
                  </Button>
                  <Button
                    type="button"
                    variant="link"
                    className="h-auto p-0 text-xs"
                    aria-expanded={helpTopic === "password"}
                    onClick={() => toggleHelp("password")}
                  >
                    비밀번호 찾기
                  </Button>
                </div>
                {helpTopic && (
                  <p role="status" className="rounded-lg bg-muted p-3 text-xs text-muted-foreground">
                    {HELP_MESSAGES[helpTopic]}
                  </p>
                )}
              </div>

              <FieldSeparator className={SEPARATOR_CLASS}>관리자 전용</FieldSeparator>
              {/* 기존 관리자 로그인 그대로: 같은 이메일 로그인을 쓰고, 역할은 백엔드가 정합니다. */}
              <Field>
                <Button type="submit" size="lg" variant="outline" disabled={busy}>
                  <ShieldCheck aria-hidden="true" />
                  관리자
                </Button>
                <FieldDescription className="text-center text-xs">
                  관리자는 위 이메일과 비밀번호를 입력한 뒤 로그인합니다.
                </FieldDescription>
              </Field>
            </FieldGroup>
          </form>
        </CardContent>
      </Card>
      <Button
        variant="ghost"
        size="sm"
        type="button"
        className="self-center text-muted-foreground"
        onClick={() => void handleGuest()}
        disabled={busy}
      >
        {guestPending ? "게스트로 시작하는 중…" : "회원이 아니신가요? 게스트로 시작하기"}
      </Button>
    </div>
  )
}
