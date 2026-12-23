"use client";

import { Chat } from "@/components/chat";
import { LoginPanel } from "@/components/login-panel";
import { useAuthStore } from "@/store/auth-store";

export default function ChatPage() {
  const user = useAuthStore((state) => state.user);

  if (!user) return <LoginPanel />;
  return <Chat displayName={user.display_name} />;
}
