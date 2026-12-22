-- 최고관리자(OWNER) 프로필 등록 예시. 20261222_member_rbac.sql 을 먼저 실행한 뒤 한 번만 실행합니다.
-- <OWNER_EMAIL>, <OWNER_REAL_NAME> 은 Supabase SQL Editor 에서만 채우고, 실제 값을 넣은 파일은 Git 에 올리지 않습니다.
-- 기존 계정(auth.users)은 바꾸지 않고 프로필만 추가합니다. OWNER 가 이미 있거나 계정을 못 찾으면 아무것도 저장하지 않고 오류로 끝납니다.
do $$
declare
  owner_id uuid;
begin
  select id into owner_id from auth.users where lower(email) = lower('<OWNER_EMAIL>');
  if owner_id is null then
    raise exception 'owner account not found';
  end if;
  insert into public.member_profiles (user_id, role, real_name, display_name, character_key)
  values (owner_id, 'owner', '<OWNER_REAL_NAME>', 'Heymugang', 'dog');
  insert into public.member_audit_logs (actor_user_id, action, target_user_id)
  values (owner_id, 'owner_seed', owner_id);
end;
$$;
