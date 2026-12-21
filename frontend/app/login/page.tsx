"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { LoginPanel } from "@/components/login-panel";
import { useAuthStore } from "@/store/auth-store";

export default function LoginPage() {
  const router = useRouter();
  const user = useAuthStore((state) => state.user);

  useEffect(() => {
    if (user) router.replace(user.isAdmin ? "/admin" : user.role === "guest" ? "/" : "/chat");
  }, [user, router]);

  if (user) return null;
  return <LoginPanel />;
}
