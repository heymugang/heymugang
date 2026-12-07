-- 헤이무강 관리자 대시보드용 Supabase SQL 스크립트
-- Supabase Dashboard > SQL Editor에서 실행하세요.

create table if not exists public.daily_visits (
  visit_date date primary key,
  visit_count integer not null default 0,
  updated_at timestamptz not null default now()
);

alter table public.daily_visits enable row level security;

grant usage on schema public to service_role;
grant select, insert, update on table public.daily_visits to service_role;

create or replace function public.increment_daily_visit(target_date date)
returns integer
language plpgsql
security definer
set search_path = public
as $$
declare
  new_count integer;
begin
  insert into public.daily_visits (visit_date, visit_count, updated_at)
  values (target_date, 1, now())
  on conflict (visit_date)
  do update set
    visit_count = public.daily_visits.visit_count + 1,
    updated_at = now()
  returning visit_count into new_count;

  return new_count;
end;
$$;

revoke all on function public.increment_daily_visit(date) from public, anon, authenticated;
grant execute on function public.increment_daily_visit(date) to service_role;
