"use client"

import { useState } from "react"
import type { FormEvent } from "react"
import Image from "next/image"

import { api } from "@/lib/api"
import { cn } from "@/lib/utils"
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

type LoginFormProps = React.ComponentProps<"div"> & {
  onLogin?: (email: string, isAdmin?: boolean) => void
  onGuest?: () => void
}

export function LoginForm({
  className,
  onLogin,
  onGuest,
  ...props
}: LoginFormProps) {
  const [mode, setMode] = useState<"login" | "signup">("login")
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [pending, setPending] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [guestPending, setGuestPending] = useState(false)

  // 게스트로 시작하기: 백엔드가 HttpOnly 게스트 세션 쿠키를 발급합니다(관리자 기능은 사용할 수 없음).
  async function handleGuest() {
    if (pending || guestPending) return
    setGuestPending(true)
    setError("")
    setNotice("")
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
    if (!trimmedEmail || !password || pending) return
    setPending(true)
    setError("")
    setNotice("")
    try {
      if (mode === "login") {
        const user = await api<{ email: string; is_admin?: boolean }>("/login", {
          email: trimmedEmail,
          password,
        })
        onLogin?.(user.email, Boolean(user.is_admin))
      } else {
        const result = await api<{
          email: string
          confirmed: boolean
          is_admin?: boolean
        }>("/signup", {
          email: trimmedEmail,
          password,
        })
        if (result.confirmed) {
          onLogin?.(result.email, Boolean(result.is_admin))
        } else {
          setNotice("가입 확인 이메일을 보냈습니다. 이메일 인증 후 로그인해 주세요.")
          setMode("login")
        }
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : mode === "login"
            ? "로그인 오류"
            : "회원가입 오류"
      )
    } finally {
      setPending(false)
    }
  }

  return (
    <div className={cn("flex flex-col gap-6", className)} {...props}>
      <Card className="overflow-hidden p-0">
        <CardContent className="grid p-0 md:grid-cols-2">
          <form className="p-6 md:p-8" onSubmit={handleSubmit}>
            <FieldGroup>
              <div className="flex flex-col items-center gap-2 text-center">
                <h1 className="text-2xl font-bold">
                  {mode === "login" ? "Welcome back" : "Create an account"}
                </h1>
                <p className="text-balance text-muted-foreground">
                  {mode === "login"
                    ? "Login to your 헤이무강 account"
                    : "Sign up for your 헤이무강 account"}
                </p>
              </div>
              <Field>
                <FieldLabel htmlFor="email">Email</FieldLabel>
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
                <div className="flex items-center">
                  <FieldLabel htmlFor="password">Password</FieldLabel>
                  <a
                    href="#"
                    className="ml-auto text-sm underline-offset-2 hover:underline"
                  >
                    Forgot your password?
                  </a>
                </div>
                <Input
                  id="password"
                  type="password"
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                />
              </Field>
              {notice && (
                <p role="status" className="text-sm text-muted-foreground">
                  {notice}
                </p>
              )}
              {error && (
                <p role="alert" className="text-sm text-destructive">
                  {error}
                </p>
              )}
              <Field>
                <Button type="submit" disabled={pending || guestPending}>
                  {pending
                    ? mode === "login"
                      ? "Logging in…"
                      : "Signing up…"
                    : mode === "login"
                      ? "Login"
                      : "Sign up"}
                </Button>
              </Field>
              <FieldSeparator className="*:data-[slot=field-separator-content]:bg-card">
                Or
              </FieldSeparator>
              <Field>
                <Button
                  variant="outline"
                  type="button"
                  onClick={() => void handleGuest()}
                  disabled={pending || guestPending}
                >
                  {guestPending ? "게스트로 시작하는 중…" : "게스트로 시작하기"}
                </Button>
                <FieldDescription className="text-center text-xs">
                  게스트는 관리자 기능을 제외한 서비스를 둘러볼 수 있어요.
                </FieldDescription>
              </Field>
              <FieldDescription className="text-center">
                {mode === "login" ? (
                  <>
                    Don&apos;t have an account?{" "}
                    <button
                      type="button"
                      className="underline underline-offset-4 hover:text-primary"
                      onClick={() => {
                        setMode("signup")
                        setError("")
                        setNotice("")
                      }}
                    >
                      Sign up
                    </button>
                  </>
                ) : (
                  <>
                    Already have an account?{" "}
                    <button
                      type="button"
                      className="underline underline-offset-4 hover:text-primary"
                      onClick={() => {
                        setMode("login")
                        setError("")
                        setNotice("")
                      }}
                    >
                      Login
                    </button>
                  </>
                )}
              </FieldDescription>
            </FieldGroup>
          </form>
          <div className="relative hidden bg-muted md:block">
            <Image
              src="/placeholder.svg"
              alt="Image"
              fill
              unoptimized
              className="object-cover dark:brightness-[0.2] dark:grayscale"
            />
          </div>
        </CardContent>
      </Card>
      <FieldDescription className="px-6 text-center">
        By clicking continue, you agree to our <a href="#">Terms of Service</a>{" "}
        and <a href="#">Privacy Policy</a>.
      </FieldDescription>
    </div>
  )
}
