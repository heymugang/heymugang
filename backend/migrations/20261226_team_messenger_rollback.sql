-- 20261226_team_messenger.sql 되돌리기: 메신저 함수·트리거·테이블만 지웁니다(회원·권한·다른 기능은 그대로).
-- 주의: 채팅 기록이 모두 사라집니다. 운영 DB 에서는 승인 후 백업을 먼저 받습니다.
-- 첨부파일 버킷(messenger-attachments)은 파일이 남아 있으면 지울 수 없으므로 여기서 지우지 않습니다.
-- 필요하면 Supabase Storage 에서 버킷을 비운 뒤 삭제합니다.

-- member_profiles 의 역할 변경 트리거(함수를 지우면 함께 지워지지만, 명시적으로 먼저 지웁니다)
drop trigger if exists messenger_profile_role on public.member_profiles;

do $$
declare
  fn record;
begin
  for fn in
    select p.oid::regprocedure as sig
      from pg_proc p join pg_namespace n on n.oid = p.pronamespace
     where n.nspname = 'public' and p.proname like 'messenger\_%'
  loop
    execute format('drop function if exists %s cascade', fn.sig);
  end loop;
end;
$$;

drop table if exists public.messenger_events;
drop table if exists public.messenger_mentions;
drop table if exists public.messenger_pins;
drop table if exists public.messenger_attachments;
drop table if exists public.messenger_typing;
drop table if exists public.messenger_member_settings;
drop table if exists public.messenger_reactions;
drop table if exists public.messenger_read_states;
drop table if exists public.messenger_messages;
drop table if exists public.messenger_room_members;
drop table if exists public.messenger_rooms;
