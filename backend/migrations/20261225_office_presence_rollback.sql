-- 20261225_office_presence.sql 되돌리기: 접속 상태 함수·테이블만 지웁니다. 회원·권한·다른 데이터는 건드리지 않습니다.

drop function if exists public.office_presence_seats(integer);
drop function if exists public.office_presence_leave(uuid, uuid);
drop function if exists public.office_presence_heartbeat(uuid, uuid);
drop table if exists public.office_presence;
