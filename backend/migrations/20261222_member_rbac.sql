-- 헤이무강 회원 권한(RBAC): 회원 프로필·역할, 서비스별 관리 권한, 권한 변경 감사 로그, 로그인 실패 제한
-- 여러 번 실행해도 안전하며(if not exists / create or replace), 기존 테이블·회원·데이터는 건드리지 않습니다.
--
-- 권한 원칙
-- - 역할은 Supabase Auth 사용자 UUID(auth.users.id) 기준으로 member_profiles 에 둡니다. 이메일로 권한을 판단하지 않습니다.
-- - member_profiles 에 있고 login_allowed = true 인 계정만 회원으로 로그인할 수 있습니다(지정 계정 허용 목록).
-- - OWNER 는 1명뿐이며, DB 트리거가 OWNER 의 삭제·비활성화·강등과 새 OWNER 지정을 막습니다(백엔드 검사와 이중 방어).
--
-- 접근 원칙(기존 테이블과 같음)
-- - RLS 를 켜고 anon·authenticated 정책을 만들지 않습니다. => 브라우저(공개 키)로는 읽기·쓰기 불가
-- - FastAPI 백엔드만 service_role 키로 접근하고, 실제 권한 검증은 백엔드 Facade 에서 합니다.
-- - 감사 로그는 service_role 도 수정·삭제할 수 없습니다(추가·조회만).
--
-- 개인정보 원칙
-- - 비밀번호는 Supabase Auth 만 보관합니다. 이 테이블들에는 비밀번호·토큰을 저장하지 않습니다.
-- - 로그인 실패 기록은 이메일·IP 원문이 아니라 백엔드가 서버 비밀키로 만든 HMAC 값만 저장하고 하루 뒤 지웁니다.

-- 1. 회원 프로필·역할
create table if not exists public.member_profiles (
  user_id uuid primary key references auth.users (id) on delete restrict,
  role text not null check (role in ('owner', 'admin', 'user')),
  -- 실제 이름: 최고관리자의 회원 관리 화면에서만 보여 줍니다.
  real_name text not null check (char_length(real_name) between 1 and 50),
  -- 화면 표시 이름: 이메일 도메인 이름(확장자 제외). 중복을 허용하고 계정은 user_id 로 구분합니다.
  display_name text not null check (char_length(display_name) between 1 and 63),
  team_name text check (team_name is null or char_length(team_name) between 1 and 50),
  login_allowed boolean not null default true,
  -- true: 최고관리자가 정한 임시 비밀번호 상태. 본인이 새 비밀번호로 바꾸기 전에는 백엔드가 회원 기능을 열지 않습니다.
  must_change_password boolean not null default false,
  -- 추후 프로필 이미지 연결용(지금은 비워 둡니다)
  avatar_url text check (avatar_url is null or char_length(avatar_url) <= 500),
  -- 화면 캐릭터(dog·penguin·fennec_fox·cat). 지정되지 않은 회원은 null
  character_key text check (character_key is null or character_key ~ '^[a-z][a-z0-9_-]{0,39}$'),
  created_by uuid references auth.users (id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- OWNER 는 한 명만 둘 수 있습니다.
create unique index if not exists member_profiles_single_owner
  on public.member_profiles (role) where role = 'owner';

create or replace function public.member_profiles_guard()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  if tg_op = 'DELETE' then
    if old.role = 'owner' then
      raise exception 'owner profile cannot be deleted' using errcode = '42501';
    end if;
    return old;
  end if;

  if tg_op = 'UPDATE' then
    if new.user_id <> old.user_id then
      raise exception 'user_id cannot be changed' using errcode = '42501';
    end if;
    if old.role = 'owner' and (new.role <> 'owner' or new.login_allowed is not true) then
      raise exception 'owner cannot be demoted or disabled' using errcode = '42501';
    end if;
    if old.role <> 'owner' and new.role = 'owner' then
      raise exception 'owner role cannot be granted' using errcode = '42501';
    end if;
    new.updated_at := now();
  end if;

  if tg_op = 'INSERT' and new.role = 'owner' and new.login_allowed is not true then
    raise exception 'owner must be allowed to log in' using errcode = '42501';
  end if;
  return new;
end;
$$;

create or replace trigger member_profiles_guard
  before insert or update or delete on public.member_profiles
  for each row execute function public.member_profiles_guard();

-- 2. 서비스별 관리 권한(추후 ADMIN 에게 담당 서비스를 부여할 때 사용, 지금은 비어 있음)
create table if not exists public.member_service_permissions (
  user_id uuid not null references public.member_profiles (user_id) on delete restrict,
  service_key text not null check (service_key ~ '^[a-z][a-z0-9_]{0,39}$'),
  granted_by uuid references auth.users (id) on delete set null,
  granted_at timestamptz not null default now(),
  primary key (user_id, service_key)
);

-- 3. 권한 변경 감사 로그(추가 전용)
create table if not exists public.member_audit_logs (
  id bigint generated always as identity primary key,
  actor_user_id uuid,
  action text not null check (action in
    ('owner_seed', 'member_create', 'role_change', 'login_allow', 'login_block', 'password_reset', 'password_change')),
  target_user_id uuid not null,
  -- 변경 전·후 역할 등 최소 정보만 담습니다. 비밀번호·토큰·이메일은 넣지 않습니다.
  detail jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists member_audit_logs_target_idx on public.member_audit_logs (target_user_id, created_at desc);

-- 4. 로그인 실패 기록(무차별 대입 방지). 서버리스 인스턴스가 여러 개여도 같은 기준으로 셉니다.
create table if not exists public.auth_login_failures (
  id bigint generated always as identity primary key,
  key_hash text not null check (char_length(key_hash) between 16 and 80),
  failed_at timestamptz not null default now()
);

create index if not exists auth_login_failures_key_idx on public.auth_login_failures (key_hash, failed_at desc);

-- 지정 시간 안의 실패 횟수가 한도를 넘었는지 확인합니다. 하루 지난 기록은 함께 지웁니다.
create or replace function public.auth_login_blocked(
  account_key text, ip_key text, window_seconds integer, account_limit integer, ip_limit integer
)
returns boolean
language plpgsql
security definer
set search_path = public
as $$
declare
  since timestamptz := now() - make_interval(secs => greatest(window_seconds, 60));
begin
  delete from public.auth_login_failures where failed_at < now() - interval '1 day';
  return (select count(*) from public.auth_login_failures where key_hash = account_key and failed_at >= since) >= account_limit
      or (select count(*) from public.auth_login_failures where key_hash = ip_key and failed_at >= since) >= ip_limit;
end;
$$;

create or replace function public.auth_login_record_failure(account_key text, ip_key text)
returns void
language sql
security definer
set search_path = public
as $$
  insert into public.auth_login_failures (key_hash) values (account_key), (ip_key);
$$;

create or replace function public.auth_login_clear(account_key text)
returns void
language sql
security definer
set search_path = public
as $$
  delete from public.auth_login_failures where key_hash = account_key;
$$;

-- 5. 회원 등록·권한 변경 함수: 권한 검사와 감사 로그 기록을 한 트랜잭션에서 처리합니다.
--    백엔드도 같은 검사를 하지만, 백엔드에 버그가 있어도 DB 가 한 번 더 막습니다(이중 방어).
--    오류 메시지는 백엔드가 구분하는 코드 문자열입니다(사용자에게 그대로 보이지 않음).
create or replace function public.member_assert_owner(actor uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  if actor is null or not exists (
    select 1 from public.member_profiles where user_id = actor and role = 'owner' and login_allowed
  ) then
    raise exception 'actor_not_owner';
  end if;
end;
$$;

create or replace function public.member_register(
  actor uuid, target uuid, new_role text, new_real_name text, new_display_name text, new_team_name text,
  new_character_key text, temporary_password boolean, attached_existing boolean
)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.member_assert_owner(actor);
  if new_role not in ('admin', 'user') then
    raise exception 'invalid_role';
  end if;
  if exists (select 1 from public.member_profiles where user_id = target) then
    raise exception 'already_registered';
  end if;
  insert into public.member_profiles (user_id, role, real_name, display_name, team_name, character_key, login_allowed, must_change_password, created_by)
  values (target, new_role, new_real_name, new_display_name, new_team_name, new_character_key, true, temporary_password, actor);
  insert into public.member_audit_logs (actor_user_id, action, target_user_id, detail)
  values (actor, 'member_create', target,
          jsonb_build_object('role', new_role, 'team_name', new_team_name, 'attached_existing', attached_existing));
end;
$$;

-- 역할 변경(new_role) 또는 로그인 허용/차단(new_login_allowed). 바꾸지 않는 값은 null 로 넘깁니다.
create or replace function public.member_update_access(
  actor uuid, target uuid, new_role text, new_login_allowed boolean
)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  current_row public.member_profiles%rowtype;
begin
  perform public.member_assert_owner(actor);
  if actor = target then
    raise exception 'self_change';
  end if;
  select * into current_row from public.member_profiles where user_id = target for update;
  if not found then
    raise exception 'not_found';
  end if;
  if current_row.role = 'owner' then
    raise exception 'target_is_owner';
  end if;

  if new_role is not null and new_role <> current_row.role then
    if new_role not in ('admin', 'user') then
      raise exception 'invalid_role';
    end if;
    update public.member_profiles set role = new_role where user_id = target;
    insert into public.member_audit_logs (actor_user_id, action, target_user_id, detail)
    values (actor, 'role_change', target, jsonb_build_object('from', current_row.role, 'to', new_role));
  end if;

  if new_login_allowed is not null and new_login_allowed <> current_row.login_allowed then
    update public.member_profiles set login_allowed = new_login_allowed where user_id = target;
    insert into public.member_audit_logs (actor_user_id, action, target_user_id, detail)
    values (actor, case when new_login_allowed then 'login_allow' else 'login_block' end, target, '{}'::jsonb);
  end if;
end;
$$;

-- 비밀번호 재설정 전 확인(대상이 OWNER·본인이면 거부)과 재설정 후 감사 로그 기록. 비밀번호 자체는 받지 않습니다.
create or replace function public.member_check_password_reset(actor uuid, target uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.member_assert_owner(actor);
  if actor = target then
    raise exception 'self_change';
  end if;
  if not exists (select 1 from public.member_profiles where user_id = target) then
    raise exception 'not_found';
  end if;
  if exists (select 1 from public.member_profiles where user_id = target and role = 'owner') then
    raise exception 'target_is_owner';
  end if;
end;
$$;

create or replace function public.member_record_password_reset(actor uuid, target uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.member_check_password_reset(actor, target);
  update public.member_profiles set must_change_password = true where user_id = target;
  insert into public.member_audit_logs (actor_user_id, action, target_user_id, detail)
  values (actor, 'password_reset', target, '{}'::jsonb);
end;
$$;

-- 본인이 새 비밀번호로 바꾼 뒤 임시 비밀번호 상태를 끝냅니다. 본인 확인(현재 비밀번호)은 백엔드가 Supabase Auth 로 합니다.
create or replace function public.member_complete_password_change(target uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  update public.member_profiles set must_change_password = false where user_id = target and login_allowed;
  if not found then
    raise exception 'not_found';
  end if;
  insert into public.member_audit_logs (actor_user_id, action, target_user_id, detail)
  values (target, 'password_change', target, '{}'::jsonb);
end;
$$;

-- 6. RLS·권한
alter table public.member_profiles enable row level security;
alter table public.member_service_permissions enable row level security;
alter table public.member_audit_logs enable row level security;
alter table public.auth_login_failures enable row level security;

revoke all on table public.member_profiles from public, anon, authenticated, service_role;
revoke all on table public.member_service_permissions from public, anon, authenticated, service_role;
revoke all on table public.member_audit_logs from public, anon, authenticated, service_role;
revoke all on table public.auth_login_failures from public, anon, authenticated, service_role;

grant usage on schema public to service_role;
-- 회원 프로필: 백엔드는 조회만 합니다. 등록·변경은 위 함수로만(검사 + 감사 로그), 삭제 권한은 없습니다(차단은 login_allowed = false).
grant select on table public.member_profiles to service_role;
-- 서비스별 권한: 추후 부여·회수 기능을 만들 때 사용합니다.
grant select on table public.member_service_permissions to service_role;
-- 감사 로그: 조회만(기록은 위 함수가 합니다). 수정·삭제 권한은 누구에게도 주지 않습니다.
grant select on table public.member_audit_logs to service_role;
-- 로그인 실패 기록: 테이블 직접 접근 없이 아래 함수로만 사용

revoke all on function public.member_profiles_guard() from public, anon, authenticated, service_role;
revoke all on function public.member_assert_owner(uuid) from public, anon, authenticated, service_role;
revoke all on function public.member_register(uuid, uuid, text, text, text, text, text, boolean, boolean) from public, anon, authenticated;
revoke all on function public.member_update_access(uuid, uuid, text, boolean) from public, anon, authenticated;
revoke all on function public.member_check_password_reset(uuid, uuid) from public, anon, authenticated;
revoke all on function public.member_record_password_reset(uuid, uuid) from public, anon, authenticated;
revoke all on function public.member_complete_password_change(uuid) from public, anon, authenticated;
revoke all on function public.auth_login_blocked(text, text, integer, integer, integer) from public, anon, authenticated;
revoke all on function public.auth_login_record_failure(text, text) from public, anon, authenticated;
revoke all on function public.auth_login_clear(text) from public, anon, authenticated;
grant execute on function public.member_register(uuid, uuid, text, text, text, text, text, boolean, boolean) to service_role;
grant execute on function public.member_update_access(uuid, uuid, text, boolean) to service_role;
grant execute on function public.member_check_password_reset(uuid, uuid) to service_role;
grant execute on function public.member_record_password_reset(uuid, uuid) to service_role;
grant execute on function public.member_complete_password_change(uuid) to service_role;
grant execute on function public.auth_login_blocked(text, text, integer, integer, integer) to service_role;
grant execute on function public.auth_login_record_failure(text, text) to service_role;
grant execute on function public.auth_login_clear(text) to service_role;

-- 최고관리자 프로필 등록(owner_seed)은 이메일·실명이 Git 에 남지 않도록 이 파일에 넣지 않습니다.
-- 운영 적용 시 20261222_owner_seed.example.sql 의 자리표시자를 SQL Editor 에서만 채워 한 번 실행합니다.
