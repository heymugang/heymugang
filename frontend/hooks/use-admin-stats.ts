"use client";

import { useEffect, useState } from "react";
import type { AdminStats } from "@/lib/admin-types";
import { api, ApiError } from "@/lib/api";

/** 관리자 통계 조회(OWNER·팀 페이지 공용). forbidden: 백엔드가 권한 없음(403)으로 거부한 상태 */
export function useAdminStats(onUnauthorized: () => void) {
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [forbidden, setForbidden] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function loadStats() {
      setLoading(true);
      setError("");
      setForbidden(false);
      try {
        const data = await api<AdminStats>("/admin/stats");
        if (active) setStats(data);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          onUnauthorized();
          return;
        }
        if (err instanceof ApiError && err.status === 403) {
          setForbidden(true);
        }
        setError(
          err instanceof Error
            ? err.message
            : "관리자 데이터를 불러오지 못했습니다."
        );
      } finally {
        if (active) setLoading(false);
      }
    }

    loadStats();
    return () => {
      active = false;
    };
  }, [onUnauthorized]);

  return { stats, loading, forbidden, error };
}
