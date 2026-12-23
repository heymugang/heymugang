-- 20261222_member_rbac.sql 되돌리기: 그 파일이 만든 테이블 4개와 함수만 지웁니다.
-- 기존 테이블(daily_visits, saju_requests, contact_messages, contact_attachments, activity_logs)과
-- 로그인 계정(auth.users)·비밀번호는 건드리지 않습니다.
--
-- 실행 전 확인
-- - 새 권한 코드(member_profiles 사용)가 배포돼 있으면 먼저 이전 버전으로 되돌립니다. 그대로 두고 실행하면 회원 로그인이 막힙니다.
-- - 회원 등록 정보와 권한 변경 감사 로그가 함께 지워집니다. 필요하면 먼저 내보냅니다.
-- - 마이그레이션 뒤에 새로 만든 로그인 계정은 auth.users 에 남습니다.
begin;

drop table if exists public.member_service_permissions;
drop table if exists public.member_audit_logs;
drop table if exists public.auth_login_failures;
drop table if exists public.member_profiles;

drop function if exists public.member_profiles_guard();
drop function if exists public.member_register(uuid, uuid, text, text, text, text, text, boolean, boolean);
drop function if exists public.member_update_access(uuid, uuid, text, boolean);
drop function if exists public.member_check_password_reset(uuid, uuid);
drop function if exists public.member_record_password_reset(uuid, uuid);
drop function if exists public.member_complete_password_change(uuid);
drop function if exists public.member_assert_owner(uuid);
drop function if exists public.auth_login_blocked(text, text, integer, integer, integer);
drop function if exists public.auth_login_record_failure(text, text);
drop function if exists public.auth_login_clear(text);

commit;
