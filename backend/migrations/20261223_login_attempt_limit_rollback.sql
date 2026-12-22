-- 20261223_login_attempt_limit.sql 되돌리기. 데이터는 지우지 않으며, 백엔드는 기존 함수로 계속 동작합니다.
drop function if exists public.auth_login_reserve(text, text, integer, integer, integer);
drop function if exists public.auth_login_release(text, text, boolean);
