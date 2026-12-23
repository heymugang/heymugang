-- HEYMUGANG OFFICE 실시간 접속 상태(OWNER·ADMIN 자리): 인증된 heartbeat 와 만료 시간
-- 여러 번 실행해도 안전하며(if not exists / create or replace), 기존 테이블·회원·권한은 건드리지 않습니다.
-- 선행 조건: 20261222_member_rbac.sql / 되돌리기: 20261225_office_presence_rollback.sql
--
-- 원칙
-- - 접속 상태는 백엔드가 인증을 확인한 OWNER·ADMIN 의 heartbeat 로만 바뀝니다(가짜·임의 값 없음).
-- - 브라우저 탭(연결)마다 한 행이며, 회원의 연결 중 하나라도 만료 전이면 '접속 중'입니다(여러 기기 지원).
-- - 만료 판단은 DB 시각(now()) 기준이라 서버 인스턴스가 여러 개여도 같습니다.
-- - IP·User-Agent·토큰·이메일은 저장하지 않습니다. 팀원에게는 자리(캐릭터)별 접속 여부만 돌려줍니다.
-- - RLS 를 켜고 정책을 만들지 않습니다. 백엔드(service_role)만 아래 함수로 접근합니다.

create table if not exists public.office_presence (
  -- 브라우저 탭이 만든 무작위 UUID(회원 계정과 묶여 있어 다른 회원이 같은 값을 써도 덮어쓸 수 없음)
  connection_id uuid primary key,
  user_id uuid not null references public.member_profiles (user_id) on delete cascade,
  last_seen_at timestamptz not null default now()
);

create index if not exists office_presence_user_idx on public.office_presence (user_id, last_seen_at desc);

-- 1. heartbeat: 접속 중인 OWNER·ADMIN 만 기록합니다. 다른 회원의 연결 ID 는 갱신하지 못합니다.
create or replace function public.office_presence_heartbeat(member uuid, connection uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  if not exists (
    select 1 from public.member_profiles
     where user_id = member and role in ('owner', 'admin') and login_allowed and not must_change_password
  ) then
    raise exception 'not_staff';
  end if;
  -- 오래된 연결 기록 정리(하루 지난 것)
  delete from public.office_presence where last_seen_at < now() - interval '1 day';
  insert into public.office_presence as p (connection_id, user_id, last_seen_at)
  values (connection, member, now())
  on conflict (connection_id) do update set last_seen_at = now()
   where p.user_id = excluded.user_id;
end;
$$;

-- 2. 나가기(로그아웃·화면 닫기): 본인의 그 연결만 지웁니다. 다른 기기의 연결은 남습니다.
create or replace function public.office_presence_leave(member uuid, connection uuid)
returns void
language sql
security definer
set search_path = public
as $$
  delete from public.office_presence where connection_id = connection and user_id = member;
$$;

-- 3. 자리별 접속 여부: 캐릭터가 지정된 OWNER·ADMIN 만, 만료 시간(30~600초) 안의 heartbeat 가 있으면 접속 중
create or replace function public.office_presence_seats(ttl_seconds integer)
returns table (character_key text, online boolean)
language sql
security definer
set search_path = public
as $$
  select p.character_key,
         exists (
           select 1 from public.office_presence o
            where o.user_id = p.user_id
              and o.last_seen_at > now() - make_interval(secs => least(greatest(ttl_seconds, 30), 600))
         ) and p.login_allowed and not p.must_change_password
    from public.member_profiles p
   where p.role in ('owner', 'admin') and p.character_key is not null;
$$;

alter table public.office_presence enable row level security;
revoke all on table public.office_presence from public, anon, authenticated, service_role;

revoke all on function public.office_presence_heartbeat(uuid, uuid) from public, anon, authenticated;
revoke all on function public.office_presence_leave(uuid, uuid) from public, anon, authenticated;
revoke all on function public.office_presence_seats(integer) from public, anon, authenticated;
grant execute on function public.office_presence_heartbeat(uuid, uuid) to service_role;
grant execute on function public.office_presence_leave(uuid, uuid) to service_role;
grant execute on function public.office_presence_seats(integer) to service_role;
