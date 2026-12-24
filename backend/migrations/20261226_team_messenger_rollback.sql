-- 20261226_team_messenger.sql 되돌리기: 메신저 함수·테이블만 지웁니다(회원·권한·다른 기능은 그대로).
-- 주의: 채팅 기록이 모두 사라집니다. 운영 DB 에서는 승인 후 백업을 먼저 받습니다.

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
drop table if exists public.messenger_typing;
drop table if exists public.messenger_member_settings;
drop table if exists public.messenger_reactions;
drop table if exists public.messenger_read_states;
drop table if exists public.messenger_messages;
drop table if exists public.messenger_room_members;
drop table if exists public.messenger_rooms;
