"use client";

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { LoginForm } from "@/components/login-form";
import { Button } from "@/components/ui/button";
import { useAuthNavigation } from "@/hooks/use-auth-navigation";

export function LoginPanel() {
  const { loginSuccess, guestStart } = useAuthNavigation();

  return (
    <div className="flex flex-1 flex-col items-center justify-center bg-muted p-6 md:p-10">
      <div className="w-full max-w-sm">
        <LoginForm onLogin={loginSuccess} onGuest={guestStart} />
        <div className="mt-2 flex justify-center">
          <Button asChild variant="ghost" size="sm">
            <Link href="/">
              <ArrowLeft />
              홈으로
            </Link>
          </Button>
        </div>
      </div>
    </div>
  );
}
