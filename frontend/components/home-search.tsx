"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { useAuthStore } from "@/store/auth-store";

export function HomeSearch() {
  const router = useRouter();
  const user = useAuthStore((state) => state.user);
  const [query, setQuery] = useState("");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim()) return;
    router.push(user ? "/chat" : "/login");
  }

  return (
    <form onSubmit={handleSubmit} className="w-full">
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
  );
}
