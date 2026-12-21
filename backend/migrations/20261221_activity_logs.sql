-- 헤이무강 접속 및 활동 이력: 방문자·게스트·회원 활동 로그 테이블, 집계·조회·보관 기간 정리 함수
-- 여러 번 실행해도 안전하며(if not exists / create or replace), 기존 테이블·데이터(daily_visits 등)는 건드리지 않습니다.
--
-- 개인정보 원칙
-- - 이름, 이메일, 전화번호, IP, User-Agent, 비밀번호, 토큰, 채팅 내용, 사주 입력 정보는 저장하지 않습니다.
-- - visitor_key / actor_key 는 백엔드가 서버 비밀키(ACTIVITY_HASH_SECRET)로 HMAC 처리한 가명이며, 원래 값으로 되돌릴 수 없습니다.
--
-- 접근 원칙
-- - RLS 를 켜고 anon·authenticated 정책을 만들지 않습니다. => 브라우저(공개 키)로는 읽기·쓰기 불가
-- - FastAPI 백엔드만 service_role 키로 접근하고, 관리자 여부는 백엔드 require_admin 에서 검증합니다.

-- 1. 활동 로그
create table if not exists public.activity_logs (
  id bigint generated always as identity primary key,
  -- 브라우저 단위 익명 방문자 가명. 방문자 → 게스트 → 회원으로 바뀌어도 같은 값이라 방문자 수를 한 번만 셉니다.
  visitor_key text not null check (char_length(visitor_key) between 8 and 40),
  actor_type text not null check (actor_type in ('visitor', 'guest', 'member')),
  -- 활동 당시 신분의 가명(v_ 방문자 / g_ 게스트 / m_ 회원)
  actor_key text not null check (char_length(actor_key) between 8 and 40),
  service text not null check (service in
    ('home', 'titanic', 'saju', 'cctv', 'chat', 'feature', 'auth', 'admin', 'other')),
  activity_type text not null check (activity_type in
    ('visit', 'page_view', 'service_use', 'login', 'signup', 'logout', 'guest_start')),
  occurred_at timestamptz not null default now(),
  -- 한국 시간(KST) 기준 날짜: 날짜 필터와 일별 집계에 씁니다.
  visit_date date not null default ((now() at time zone 'Asia/Seoul')::date),
  -- 새로고침 중복 방지 키(같은 신분의 하루 첫 접속, 30분 단위 페이지 조회). 서비스 이용 등은 null 로 매번 기록합니다.
  dedupe_key text unique
);

create index if not exists activity_logs_visit_date_idx
  on public.activity_logs (visit_date desc, occurred_at desc);
create index if not exists activity_logs_actor_type_idx
  on public.activity_logs (actor_type, visit_date);
create index if not exists activity_logs_service_idx
  on public.activity_logs (service, visit_date);
create index if not exists activity_logs_visitor_idx
  on public.activity_logs (visit_date, visitor_key);

alter table public.activity_logs enable row level security;
-- 이 프로젝트의 기본 권한은 새 테이블에 anon·authenticated·service_role 의 TRUNCATE·REFERENCES·TRIGGER·MAINTAIN 을 줍니다.
-- 모두 회수한 뒤 백엔드에 필요한 권한(조회·추가·보관 기간 삭제)만 service_role 에 다시 줍니다.
revoke all on table public.activity_logs from public, anon, authenticated, service_role;
grant usage on schema public to service_role;
grant select, insert, delete on table public.activity_logs to service_role;

-- 2. 일별 집계: 브라우저(visitor_key)마다 그날의 가장 높은 신분(회원 > 게스트 > 방문자)으로 한 번만 셉니다.
create or replace function public.activity_daily_summary(target_date date)
returns jsonb
language sql
stable
security definer
set search_path = public
as $$
  with per_visitor as (
    select visitor_key,
           max(case actor_type when 'member' then 3 when 'guest' then 2 else 1 end) as role_rank
    from public.activity_logs
    where visit_date = target_date
    group by visitor_key
  ),
  usage_today as (
    select service, count(*) as use_count
    from public.activity_logs
    where visit_date = target_date and activity_type = 'service_use'
    group by service
  ),
  usage_all as (
    select service, count(*) as use_count
    from public.activity_logs
    where activity_type = 'service_use'
    group by service
  )
  select jsonb_build_object(
    'total_visitors', (select count(*) from per_visitor),
    'member_visitors', (select count(*) from per_visitor where role_rank = 3),
    'guest_visitors', (select count(*) from per_visitor where role_rank = 2),
    'anonymous_visitors', (select count(*) from per_visitor where role_rank = 1),
    'service_usage_today', coalesce((select jsonb_object_agg(service, use_count) from usage_today), '{}'::jsonb),
    'service_usage_retained', coalesce((select jsonb_object_agg(service, use_count) from usage_all), '{}'::jsonb)
  );
$$;

-- 3. 활동 이력 조회: 날짜·신분·서비스 필터, 정렬, 페이지. first_seen_at = 그 신분이 그날 처음 접속한 시각
create or replace function public.activity_log_page(
  target_date date default null,
  filter_actor_type text default null,
  filter_service text default null,
  newest_first boolean default true,
  page_limit integer default 50,
  page_offset integer default 0
)
returns table (
  id bigint,
  actor_type text,
  actor_key text,
  service text,
  activity_type text,
  occurred_at timestamptz,
  first_seen_at timestamptz,
  total_count bigint
)
language sql
stable
security definer
set search_path = public
as $$
  with base as (
    select l.id, l.actor_type, l.actor_key, l.service, l.activity_type, l.occurred_at,
           min(l.occurred_at) over (partition by l.actor_key, l.visit_date) as first_seen_at
    from public.activity_logs l
    where target_date is null or l.visit_date = target_date
  ),
  filtered as (
    select * from base
    where (filter_actor_type is null or base.actor_type = filter_actor_type)
      and (filter_service is null or base.service = filter_service)
  )
  select f.id, f.actor_type, f.actor_key, f.service, f.activity_type, f.occurred_at, f.first_seen_at,
         count(*) over () as total_count
  from filtered f
  order by case when newest_first then f.occurred_at end desc,
           case when not newest_first then f.occurred_at end asc,
           f.id desc
  limit least(greatest(page_limit, 1), 200)
  offset greatest(page_offset, 0);
$$;

-- 4. 보관 기간이 지난 로그 삭제
create or replace function public.purge_activity_logs(retention_days integer)
returns integer
language plpgsql
security definer
set search_path = public
as $$
declare
  deleted_count integer;
begin
  delete from public.activity_logs
  where occurred_at < now() - make_interval(days => greatest(retention_days, 1));
  get diagnostics deleted_count = row_count;
  return deleted_count;
end;
$$;

revoke all on function public.activity_daily_summary(date) from public, anon, authenticated;
revoke all on function public.activity_log_page(date, text, text, boolean, integer, integer) from public, anon, authenticated;
revoke all on function public.purge_activity_logs(integer) from public, anon, authenticated;
grant execute on function public.activity_daily_summary(date) to service_role;
grant execute on function public.activity_log_page(date, text, text, boolean, integer, integer) to service_role;
grant execute on function public.purge_activity_logs(integer) to service_role;

-- 5. 보관 기간 자동 정리(Supabase Cron): 매일 03:00 KST(18:00 UTC)에 90일이 지난 로그를 삭제합니다.
-- 보관 기간을 바꾸려면 아래 90 을 바꿔 다시 실행합니다(같은 이름의 작업은 덮어씁니다).
create extension if not exists pg_cron with schema pg_catalog;

select cron.schedule(
  'purge-activity-logs',
  '0 18 * * *',
  $$select public.purge_activity_logs(90);$$
);
