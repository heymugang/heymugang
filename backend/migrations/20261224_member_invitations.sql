-- 헤이무강 회원 초대 메일·최초 비밀번호 설정 링크
-- 여러 번 실행해도 안전하며(if not exists / create or replace), 기존 테이블·회원·비밀번호·권한은 건드리지 않습니다.
-- 선행 조건: 20261222_member_rbac.sql / 되돌리기: 20261224_member_invitations_rollback.sql
--
-- 링크 원칙
-- - 링크 토큰은 백엔드가 만든 256비트 난수입니다. DB 에는 SHA-256 해시만 저장하고 원문은 어디에도 저장하지 않습니다(위조·유출 방지).
-- - 한 회원에게 유효한 링크는 하나뿐입니다. 새로 발급하면 이전 링크는 즉시 무효가 됩니다(재발송 시 무효화).
-- - 링크는 비밀번호를 실제로 제출할 때만 사용 처리됩니다. 메일 보안 스캐너가 링크를 미리 열어도 소모되지 않습니다.
-- - 사용·만료·무효화된 링크는 다시 쓸 수 없습니다(member_invitation_claim 이 한 번만 성공).
--
-- 접근 원칙(기존 테이블과 같음)
-- - RLS 를 켜고 anon·authenticated 정책을 만들지 않습니다. => 브라우저(공개 키)로는 읽기·쓰기 불가
-- - FastAPI 백엔드만 service_role 키로 조회하고, 변경은 아래 함수로만 합니다.

create table if not exists public.member_invitations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.member_profiles (user_id) on delete restrict,
  token_hash text not null unique check (token_hash ~ '^[0-9a-f]{64}$'),
  -- 발송 상태: pending(발송 중) / sent(Resend 접수) / failed(발송 실패, 링크도 무효)
  delivery_status text not null default 'pending' check (delivery_status in ('pending', 'sent', 'failed')),
  resend_email_id text check (resend_email_id is null or char_length(resend_email_id) <= 100),
  created_by uuid references auth.users (id) on delete set null,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null,
  sent_at timestamptz,
  used_at timestamptz,
  revoked_at timestamptz
);

-- 회원마다 아직 쓰이지 않고 무효화되지 않은 링크는 하나만 둘 수 있습니다.
create unique index if not exists member_invitations_one_active
  on public.member_invitations (user_id) where used_at is null and revoked_at is null;
create index if not exists member_invitations_user_idx
  on public.member_invitations (user_id, created_at desc);

-- 1. 발급: 최고관리자만. 이전 링크를 무효화하고 새 링크(해시)를 저장합니다.
--    대상: OWNER·본인이 아니고, 로그인이 허용되어 있으며, 아직 최초 비밀번호를 정하지 않은 회원
create or replace function public.member_invitation_issue(
  actor uuid, target uuid, new_token_hash text, valid_seconds integer
)
returns json
language plpgsql
security definer
set search_path = public
as $$
declare
  profile public.member_profiles%rowtype;
  created public.member_invitations%rowtype;
begin
  perform public.member_assert_owner(actor);
  if actor = target then
    raise exception 'self_change';
  end if;
  select * into profile from public.member_profiles where user_id = target for update;
  if not found then
    raise exception 'not_found';
  end if;
  if profile.role = 'owner' then
    raise exception 'target_is_owner';
  end if;
  if not profile.login_allowed then
    raise exception 'login_blocked';
  end if;
  if not profile.must_change_password then
    raise exception 'invitation_not_needed';
  end if;
  -- 연속 발송 방지: 같은 회원에게 30초 안에 다시 발급하지 않습니다(동시 클릭으로 메일 두 통이 나가고 첫 링크가 바로 무효가 되는 것 방지).
  -- 위의 for update 잠금으로 같은 회원의 발급은 한 번에 하나씩 처리되므로 동시 요청도 이 검사를 함께 통과하지 못합니다.
  if exists (
    select 1 from public.member_invitations
     where user_id = target and delivery_status <> 'failed' and created_at > now() - interval '30 seconds'
  ) then
    raise exception 'invitation_too_soon';
  end if;

  update public.member_invitations set revoked_at = now()
   where user_id = target and used_at is null and revoked_at is null;
  insert into public.member_invitations (user_id, token_hash, created_by, expires_at)
  values (target, new_token_hash, actor, now() + make_interval(secs => least(greatest(valid_seconds, 600), 7 * 24 * 3600)))
  returning * into created;
  return json_build_object('invitation_id', created.id, 'expires_at', created.expires_at);
end;
$$;

-- 2. 발송 결과 기록. 실패하면 그 링크도 무효화합니다(아무도 받지 못한 링크).
create or replace function public.member_invitation_mark_delivery(invitation uuid, delivered boolean, email_id text)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  update public.member_invitations
     set delivery_status = case when delivered then 'sent' else 'failed' end,
         resend_email_id = left(email_id, 100),
         sent_at = case when delivered then now() else sent_at end,
         revoked_at = case when delivered then revoked_at else coalesce(revoked_at, now()) end
   where id = invitation and delivery_status = 'pending';
end;
$$;

-- 3. 사용 처리: 유효한 링크를 한 번만 사용 처리합니다(동시 제출도 한 요청만 성공).
create or replace function public.member_invitation_claim(token text)
returns json
language plpgsql
security definer
set search_path = public
as $$
declare
  claimed public.member_invitations%rowtype;
begin
  update public.member_invitations i
     set used_at = now()
   where i.token_hash = token
     and i.used_at is null and i.revoked_at is null and i.expires_at > now()
     and i.delivery_status = 'sent'
     and exists (
       select 1 from public.member_profiles p
        where p.user_id = i.user_id and p.role <> 'owner' and p.login_allowed and p.must_change_password
     )
  returning * into claimed;
  if not found then
    raise exception 'invitation_invalid';
  end if;
  return json_build_object('invitation_id', claimed.id, 'user_id', claimed.user_id);
end;
$$;

-- 4. 사용 처리 되돌리기: 비밀번호 저장이 실패했을 때만(예: 약한 비밀번호) 같은 링크로 다시 시도할 수 있게 합니다.
create or replace function public.member_invitation_unclaim(invitation uuid)
returns void
language sql
security definer
set search_path = public
as $$
  update public.member_invitations set used_at = null
   where id = invitation and used_at is not null and revoked_at is null and expires_at > now();
$$;

-- 5. RLS·권한
alter table public.member_invitations enable row level security;
revoke all on table public.member_invitations from public, anon, authenticated, service_role;
-- 백엔드는 조회만 합니다(token_hash 는 조회 조건으로만 쓰고 응답으로 내보내지 않음). 변경은 위 함수로만 합니다.
grant select on table public.member_invitations to service_role;

revoke all on function public.member_invitation_issue(uuid, uuid, text, integer) from public, anon, authenticated;
revoke all on function public.member_invitation_mark_delivery(uuid, boolean, text) from public, anon, authenticated;
revoke all on function public.member_invitation_claim(text) from public, anon, authenticated;
revoke all on function public.member_invitation_unclaim(uuid) from public, anon, authenticated;
grant execute on function public.member_invitation_issue(uuid, uuid, text, integer) to service_role;
grant execute on function public.member_invitation_mark_delivery(uuid, boolean, text) to service_role;
grant execute on function public.member_invitation_claim(text) to service_role;
grant execute on function public.member_invitation_unclaim(uuid) to service_role;
