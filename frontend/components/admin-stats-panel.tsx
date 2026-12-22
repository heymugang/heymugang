import { SERVICE_LABELS, type AdminStats } from "@/lib/admin-types";

/** 방문자 통계와 서비스별 이용 횟수(OWNER·팀 페이지 공용). 집계 숫자만 있고 회원 개인정보는 없습니다. */
export function AdminStatsPanel({ stats, loading }: { stats: AdminStats | null; loading: boolean }) {
  return (
    <>
      <div className="mt-10 grid max-w-5xl grid-cols-2 gap-4 lg:grid-cols-5">
        {[
          { label: "오늘 전체 방문자", value: stats?.today_total_visitors, note: "회원·게스트 전환 중복 제외" },
          { label: "오늘 회원 방문자", value: stats?.today_member_visitors, note: "로그인 회원" },
          { label: "오늘 게스트 방문자", value: stats?.today_guest_visitors, note: "게스트로 시작" },
          { label: "오늘 비로그인 방문자", value: stats?.today_anonymous_visitors, note: "익명 방문자" },
          { label: "전체 회원", value: stats?.total_members, note: "자동 집계" },
        ].map((card) => (
          <div
            key={card.label}
            className="flex flex-col items-center justify-center border border-foreground/70 bg-background px-4 py-6 text-center"
          >
            <span className="text-sm font-medium">{card.label}</span>
            <span className="my-2 text-3xl font-bold tracking-tight">
              {loading ? "…" : card.value !== undefined ? `${card.value}명` : "-"}
            </span>
            <span className="text-xs text-muted-foreground">{card.note}</span>
          </div>
        ))}
      </div>
      {stats && (
        <p className="mt-2 text-xs text-muted-foreground">
          기존 브라우저 기준 오늘 방문자 집계: {stats.today_visitors}명
        </p>
      )}

      <section aria-labelledby="service-usage-title" className="mt-8 max-w-5xl">
        <h3 id="service-usage-title" className="text-lg font-semibold">
          서비스별 이용 횟수
        </h3>
        <div className="mt-3 overflow-x-auto border border-foreground/70">
          <table className="w-full min-w-[420px] text-sm">
            <thead className="bg-muted/60 text-left text-xs text-muted-foreground">
              <tr>
                <th scope="col" className="px-4 py-2.5 font-medium">서비스</th>
                <th scope="col" className="px-4 py-2.5 text-right font-medium">오늘</th>
                <th scope="col" className="px-4 py-2.5 text-right font-medium">최근 90일</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {stats ? (
                stats.service_usage.map((usage) => (
                  <tr key={usage.service}>
                    <td className="px-4 py-2.5">{SERVICE_LABELS[usage.service]}</td>
                    <td className="px-4 py-2.5 text-right tabular-nums">{usage.today_count}회</td>
                    <td className="px-4 py-2.5 text-right tabular-nums">{usage.retained_count}회</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={3} className="px-4 py-6 text-center text-muted-foreground">
                    {loading ? "불러오는 중…" : "-"}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
