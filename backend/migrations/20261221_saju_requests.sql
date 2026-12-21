-- 헤이무강 만수도령: 사주한입 요청 현황·처리 상태 저장용 테이블
-- Supabase Dashboard > SQL Editor 에서 한 번 실행하세요.
-- 여러 번 실행해도 안전하며(if not exists), 기존 테이블·데이터를 지우거나 초기화하지 않습니다.
--
-- 저장 원칙
-- - 요청 ID, 요청 시간, 처리 상태, 완료 시간만 저장합니다.
-- - 이름, 생년월일, 태어난 시간, 성별, 사주 결과 등 개인 정보와 풀이 결과는 저장하지 않습니다.
--
-- 접근 원칙
-- - RLS 를 켜고 anon·authenticated 용 정책을 만들지 않습니다. => 브라우저(공개 키)로는 읽기·쓰기 불가
-- - FastAPI 백엔드만 service_role 키로 접근하며, 관리자 여부는 백엔드 require_admin 에서 검증합니다.

create table if not exists public.saju_requests (
  id uuid primary key default gen_random_uuid(),
  requested_at timestamptz not null default now(),
  status text not null default 'processing'
    check (status in ('processing', 'completed', 'failed')),
  completed_at timestamptz
);

create index if not exists saju_requests_requested_at_idx
  on public.saju_requests (requested_at desc);
create index if not exists saju_requests_status_idx
  on public.saju_requests (status, requested_at desc);

alter table public.saju_requests enable row level security;

revoke all on table public.saju_requests from public, anon, authenticated;

grant usage on schema public to service_role;
grant select, insert, update on table public.saju_requests to service_role;
