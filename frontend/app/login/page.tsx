"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { LoginPanel } from "@/components/login-panel";
import { homePath } from "@/lib/home-path";
import { useAuthStore } from "@/store/auth-store";

export default function LoginPage() {
  const router = useRouter();
  const user = useAuthStore((state) => state.user);

  useEffect(() => {
    if (user) router.replace(homePath(user.role));
  }, [user, router]);

  if (user) return null;
  return <LoginPanel />;
}
