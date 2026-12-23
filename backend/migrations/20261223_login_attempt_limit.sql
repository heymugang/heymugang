-- 로그인 시도 제한 보완: '확인'과 '기록'을 한 번에 처리해 동시 요청으로 한도를 넘지 못하게 합니다.
-- 기존 방식(auth_login_blocked 로 확인 → 비밀번호 검사 → auth_login_record_failure 로 기록)은 확인과 기록 사이에
-- 들어온 동시 요청이 모두 통과할 수 있었습니다. 이제 비밀번호를 검사하기 전에 시도를 먼저 기록하고, 맞으면 되돌립니다.
--
-- - 새 함수 2개만 추가합니다. 테이블·기존 함수·기존 데이터는 바꾸지 않습니다(여러 번 실행해도 안전).
-- - 선행 조건: 20261222_member_rbac.sql / 되돌리기: 20261223_login_attempt_limit_rollback.sql
-- - 적용 전에도 백엔드는 기존 함수로 동작합니다(동시 요청 보완만 빠짐).

-- true: 한도를 넘어 막힘(기록하지 않음), false: 시도 1건을 기록하고 통과
create or replace function public.auth_login_reserve(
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
  -- 같은 계정·같은 IP 의 시도를 한 줄로 세웁니다(트랜잭션이 끝나면 자동 해제). 항상 계정 → IP 순서라 교착이 없습니다.
  perform pg_advisory_xact_lock(hashtextextended(account_key, 0));
  perform pg_advisory_xact_lock(hashtextextended(ip_key, 0));
  delete from public.auth_login_failures where failed_at < now() - interval '1 day';
  if (select count(*) from public.auth_login_failures where key_hash = account_key and failed_at >= since) >= account_limit
     or (select count(*) from public.auth_login_failures where key_hash = ip_key and failed_at >= since) >= ip_limit then
    return true;
  end if;
  insert into public.auth_login_failures (key_hash) values (account_key), (ip_key);
  return false;
end;
$$;

-- 실패가 아닌 시도의 기록을 되돌립니다. clear_account = true(비밀번호가 맞음)이면 그 계정+IP 의 실패 기록도 모두 지웁니다.
create or replace function public.auth_login_release(account_key text, ip_key text, clear_account boolean)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  delete from public.auth_login_failures where id = (
    select id from public.auth_login_failures where key_hash = ip_key order by id desc limit 1
  );
  if clear_account then
    delete from public.auth_login_failures where key_hash = account_key;
  else
    delete from public.auth_login_failures where id = (
      select id from public.auth_login_failures where key_hash = account_key order by id desc limit 1
    );
  end if;
end;
$$;

revoke all on function public.auth_login_reserve(text, text, integer, integer, integer) from public, anon, authenticated;
revoke all on function public.auth_login_release(text, text, boolean) from public, anon, authenticated;
grant execute on function public.auth_login_reserve(text, text, integer, integer, integer) to service_role;
grant execute on function public.auth_login_release(text, text, boolean) to service_role;
