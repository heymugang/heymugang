-- 20261224_member_invitations.sql 되돌리기: 초대 링크 함수·테이블만 지웁니다.
-- 회원 계정·비밀번호·권한(member_profiles)·감사 로그는 건드리지 않습니다. 발급된 초대 링크는 모두 쓸 수 없게 됩니다.

drop function if exists public.member_invitation_unclaim(uuid);
drop function if exists public.member_invitation_claim(text);
drop function if exists public.member_invitation_mark_delivery(uuid, boolean, text);
drop function if exists public.member_invitation_issue(uuid, uuid, text, integer);
drop table if exists public.member_invitations;
