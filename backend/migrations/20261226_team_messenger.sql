-- HEYMUGANG TEAM 메신저(1차): 채팅방·참여자·메시지·읽음·감정 반응·개인 설정·입력 중·동기화 이벤트
-- 여러 번 실행해도 안전하며(if not exists / create or replace), 기존 테이블·회원·권한은 건드리지 않습니다.
-- 선행 조건: 20261222_member_rbac.sql / 되돌리기: 20261226_team_messenger_rollback.sql
--
-- 접근 원칙(office_presence 와 같음)
-- - RLS 를 켜고 정책을 만들지 않습니다. 테이블은 service_role 도 직접 읽고 쓰지 못하고, 아래 함수로만 접근합니다.
-- - 모든 함수가 요청한 회원이 '현재' OWNER·ADMIN(로그인 허용, 임시 비밀번호 아님)인지 확인합니다.
-- - 채팅방 내용은 그 방에 참여 중인(left_at 이 비어 있는) 회원만 볼 수 있습니다. OWNER 도 예외가 없습니다.
--
-- 기록 접근 범위
-- - 각 회원은 방에 참여한 시각(joined_at) 이후의 메시지만 봅니다.
--   전체 팀 방은 메신저를 처음 연 시각, 그룹 방은 초대된 시각, 1:1 방은 방이 만들어진 시각입니다.
-- - 그룹 방을 나갔다가 다시 초대되면 다시 초대된 시각부터 봅니다(이전 기록은 보이지 않음).
-- - 권한이 해제된 회원(USER 강등·로그인 차단·임시 비밀번호)은 즉시 모든 방에 접근할 수 없고 참여자 목록에서도 빠집니다.
--   보낸 메시지는 남아 다른 팀원에게 보입니다. 권한이 다시 부여되면 원래 참여 시각 기준으로 다시 볼 수 있습니다.
--
-- 동기화
-- - 메시지·반응·읽음·방 변경은 트리거가 messenger_events 에 순번을 남기고, 백엔드는 순번(cursor) 이후 이벤트만 가져갑니다.
-- - 같은 client_message_id 로 다시 보낸 메시지는 한 번만 저장됩니다(중복 저장 방지).

-- 1. 테이블
create table if not exists public.messenger_rooms (
  id uuid primary key default gen_random_uuid(),
  kind text not null check (kind in ('team', 'group', 'direct')),
  name text check (name is null or char_length(name) between 1 and 40),
  -- 1:1 방 중복 방지: 두 회원 UUID 를 정렬해 이은 값
  direct_key text unique,
  created_by uuid references public.member_profiles (user_id) on delete set null,
  created_at timestamptz not null default now(),
  last_message_at timestamptz not null default now(),
  check ((kind = 'direct') = (direct_key is not null))
);

-- 전체 팀 방은 하나뿐입니다.
create unique index if not exists messenger_rooms_single_team on public.messenger_rooms (kind) where kind = 'team';
insert into public.messenger_rooms (kind, name) values ('team', 'HEYMUGANG TEAM') on conflict do nothing;

create table if not exists public.messenger_room_members (
  room_id uuid not null references public.messenger_rooms (id) on delete cascade,
  user_id uuid not null references public.member_profiles (user_id) on delete cascade,
  joined_at timestamptz not null default now(),
  left_at timestamptz,
  primary key (room_id, user_id)
);
create index if not exists messenger_room_members_user_idx on public.messenger_room_members (user_id) where left_at is null;

create table if not exists public.messenger_messages (
  id bigint generated always as identity primary key,
  room_id uuid not null references public.messenger_rooms (id) on delete cascade,
  sender_id uuid references public.member_profiles (user_id) on delete set null,
  client_message_id uuid not null,
  body text not null default '' check (char_length(body) <= 4000),
  reply_to_id bigint references public.messenger_messages (id) on delete set null,
  created_at timestamptz not null default now(),
  edited_at timestamptz,
  deleted_at timestamptz,
  unique (sender_id, client_message_id)
);
create index if not exists messenger_messages_room_idx on public.messenger_messages (room_id, id desc);

create table if not exists public.messenger_read_states (
  room_id uuid not null references public.messenger_rooms (id) on delete cascade,
  user_id uuid not null references public.member_profiles (user_id) on delete cascade,
  last_read_message_id bigint not null default 0,
  updated_at timestamptz not null default now(),
  primary key (room_id, user_id)
);

create table if not exists public.messenger_reactions (
  message_id bigint not null references public.messenger_messages (id) on delete cascade,
  user_id uuid not null references public.member_profiles (user_id) on delete cascade,
  -- 화면 이모지: heart ❤️ / thumbs_up 👍 / thumbs_down 👎 / laugh 😂 / exclamation ❗ / question ❓
  reaction text not null check (reaction in ('heart', 'thumbs_up', 'thumbs_down', 'laugh', 'exclamation', 'question')),
  created_at timestamptz not null default now(),
  primary key (message_id, user_id, reaction)
);

create table if not exists public.messenger_member_settings (
  room_id uuid not null references public.messenger_rooms (id) on delete cascade,
  user_id uuid not null references public.member_profiles (user_id) on delete cascade,
  pinned boolean not null default false,
  muted boolean not null default false,
  updated_at timestamptz not null default now(),
  primary key (room_id, user_id)
);

create table if not exists public.messenger_typing (
  room_id uuid not null references public.messenger_rooms (id) on delete cascade,
  user_id uuid not null references public.member_profiles (user_id) on delete cascade,
  expires_at timestamptz not null,
  primary key (room_id, user_id)
);

create table if not exists public.messenger_events (
  id bigint generated always as identity primary key,
  room_id uuid not null references public.messenger_rooms (id) on delete cascade,
  kind text not null check (kind in ('message', 'read', 'room')),
  message_id bigint,
  actor_id uuid,
  created_at timestamptz not null default now()
);
create index if not exists messenger_events_room_idx on public.messenger_events (room_id, id);
create index if not exists messenger_events_created_idx on public.messenger_events (created_at);

-- 2. 이벤트 트리거
create or replace function public.messenger_on_message()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  if tg_op = 'INSERT' then
    update public.messenger_rooms set last_message_at = new.created_at where id = new.room_id;
  end if;
  insert into public.messenger_events (room_id, kind, message_id, actor_id)
  values (new.room_id, 'message', new.id, new.sender_id);
  return new;
end;
$$;

drop trigger if exists messenger_messages_event on public.messenger_messages;
create trigger messenger_messages_event
  after insert or update of body, edited_at, deleted_at on public.messenger_messages
  for each row execute function public.messenger_on_message();

create or replace function public.messenger_on_reaction()
returns trigger
language plpgsql
set search_path = public
as $$
declare
  row_data public.messenger_reactions;
begin
  row_data := case when tg_op = 'DELETE' then old else new end;
  insert into public.messenger_events (room_id, kind, message_id, actor_id)
  select m.room_id, 'message', m.id, row_data.user_id
    from public.messenger_messages m where m.id = row_data.message_id;
  return null;
end;
$$;

drop trigger if exists messenger_reactions_event on public.messenger_reactions;
create trigger messenger_reactions_event
  after insert or delete on public.messenger_reactions
  for each row execute function public.messenger_on_reaction();

create or replace function public.messenger_on_read()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  insert into public.messenger_events (room_id, kind, message_id, actor_id)
  values (new.room_id, 'read', new.last_read_message_id, new.user_id);
  return new;
end;
$$;

drop trigger if exists messenger_read_states_event on public.messenger_read_states;
create trigger messenger_read_states_event
  after insert or update of last_read_message_id on public.messenger_read_states
  for each row execute function public.messenger_on_read();

create or replace function public.messenger_on_member_change()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  insert into public.messenger_events (room_id, kind, actor_id) values (new.room_id, 'room', new.user_id);
  return new;
end;
$$;

drop trigger if exists messenger_room_members_event on public.messenger_room_members;
create trigger messenger_room_members_event
  after insert or update of joined_at, left_at on public.messenger_room_members
  for each row execute function public.messenger_on_member_change();

create or replace function public.messenger_on_room_rename()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  insert into public.messenger_events (room_id, kind) values (new.id, 'room');
  return new;
end;
$$;

drop trigger if exists messenger_rooms_event on public.messenger_rooms;
create trigger messenger_rooms_event
  after update of name on public.messenger_rooms
  for each row execute function public.messenger_on_room_rename();

-- 3. 권한 확인 도우미(백엔드에 직접 열지 않음)
create or replace function public.messenger_is_staff(member uuid)
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (
    select 1 from public.member_profiles
     where user_id = member and role in ('owner', 'admin') and login_allowed and not must_change_password
  );
$$;

create or replace function public.messenger_assert_staff(member uuid)
returns void
language plpgsql
stable
security definer
set search_path = public
as $$
begin
  if not public.messenger_is_staff(member) then
    raise exception 'not_staff';
  end if;
end;
$$;

create or replace function public.messenger_team_room()
returns uuid
language sql
stable
security definer
set search_path = public
as $$
  select id from public.messenger_rooms where kind = 'team' limit 1;
$$;

-- 참여 확인: 참여 중이면 참여 시각을 돌려줍니다. 전체 팀 방은 처음 열 때 자동으로 참여합니다.
create or replace function public.messenger_assert_member(member uuid, room uuid)
returns timestamptz
language plpgsql
security definer
set search_path = public
as $$
declare
  joined timestamptz;
begin
  perform public.messenger_assert_staff(member);
  select m.joined_at into joined
    from public.messenger_room_members m
   where m.room_id = room and m.user_id = member and m.left_at is null;
  if joined is null then
    if room is not distinct from public.messenger_team_room() then
      insert into public.messenger_room_members (room_id, user_id) values (room, member)
      on conflict (room_id, user_id) do update set left_at = null
      returning joined_at into joined;
    else
      raise exception 'not_member';
    end if;
  end if;
  return joined;
end;
$$;

-- 4. 백엔드가 호출하는 함수
-- 4-1. 팀원 목록(현재 OWNER·ADMIN)
create or replace function public.messenger_staff(member uuid)
returns table (user_id uuid, display_name text, character_key text, role text)
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.messenger_assert_staff(member);
  return query
  select p.user_id, p.display_name, p.character_key, p.role
    from public.member_profiles p
   where p.role in ('owner', 'admin') and p.login_allowed and not p.must_change_password
   order by case p.role when 'owner' then 0 else 1 end, p.display_name;
end;
$$;

-- 4-2. 보낸 사람 표시 이름(권한이 해제된 회원 포함, 이름·캐릭터만)
create or replace function public.messenger_profiles(member uuid, ids uuid[])
returns table (user_id uuid, display_name text, character_key text)
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.messenger_assert_staff(member);
  return query
  select p.user_id, p.display_name, p.character_key from public.member_profiles p where p.user_id = any (ids);
end;
$$;

-- 4-3. 내 채팅방 목록(마지막 메시지·읽지 않은 수·참여자 포함)
create or replace function public.messenger_rooms_for(member uuid)
returns table (
  room_id uuid, kind text, name text, joined_at timestamptz, pinned boolean, muted boolean,
  last_message_at timestamptz, last_message_id bigint, last_sender_id uuid, last_body text, last_deleted boolean,
  unread_count integer, member_ids uuid[]
)
language plpgsql
security definer
set search_path = public
as $$
#variable_conflict use_column
begin
  perform public.messenger_assert_member(member, public.messenger_team_room());
  return query
  select r.id, r.kind, r.name, m.joined_at, coalesce(s.pinned, false), coalesce(s.muted, false),
         r.last_message_at, lm.id, lm.sender_id,
         case when lm.deleted_at is null then left(lm.body, 120) else '' end,
         coalesce(lm.deleted_at is not null, false),
         (select count(*)::integer from public.messenger_messages x
           where x.room_id = r.id and x.created_at >= m.joined_at and x.deleted_at is null
             and x.sender_id is distinct from member and x.id > coalesce(rs.last_read_message_id, 0)),
         (select array_agg(o.user_id order by o.joined_at) from public.messenger_room_members o
           where o.room_id = r.id and o.left_at is null and public.messenger_is_staff(o.user_id))
    from public.messenger_room_members m
    join public.messenger_rooms r on r.id = m.room_id
    left join public.messenger_member_settings s on s.room_id = r.id and s.user_id = member
    left join public.messenger_read_states rs on rs.room_id = r.id and rs.user_id = member
    left join lateral (
      select x.id, x.sender_id, x.body, x.deleted_at from public.messenger_messages x
       where x.room_id = r.id and x.created_at >= m.joined_at
       order by x.id desc limit 1
    ) lm on true
   where m.user_id = member and m.left_at is null;
end;
$$;

-- 4-4. 방 참여자와 읽음 위치(읽지 않은 인원 계산용)
create or replace function public.messenger_room_members(member uuid, room uuid)
returns table (user_id uuid, joined_at timestamptz, last_read_message_id bigint)
language plpgsql
security definer
set search_path = public
as $$
#variable_conflict use_column
begin
  perform public.messenger_assert_member(member, room);
  return query
  select o.user_id, o.joined_at, coalesce(rs.last_read_message_id, 0)
    from public.messenger_room_members o
    left join public.messenger_read_states rs on rs.room_id = o.room_id and rs.user_id = o.user_id
   where o.room_id = room and o.left_at is null and public.messenger_is_staff(o.user_id)
   order by o.joined_at;
end;
$$;

-- 4-5. 그룹 방 만들기: 이름 1~40자, 나를 뺀 팀원 1명 이상
create or replace function public.messenger_create_group(member uuid, room_name text, members uuid[])
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare
  others uuid[];
  new_room uuid;
begin
  perform public.messenger_assert_staff(member);
  room_name := btrim(coalesce(room_name, ''));
  if char_length(room_name) not between 1 and 40 then
    raise exception 'invalid';
  end if;
  select coalesce(array_agg(distinct x), '{}') into others from unnest(members) x where x <> member;
  if cardinality(others) = 0 or exists (select 1 from unnest(others) x where not public.messenger_is_staff(x)) then
    raise exception 'invalid';
  end if;
  insert into public.messenger_rooms (kind, name, created_by) values ('group', room_name, member) returning id into new_room;
  insert into public.messenger_room_members (room_id, user_id)
  select new_room, x from unnest(array_append(others, member)) x;
  return new_room;
end;
$$;

-- 4-6. 1:1 방 열기(같은 두 사람의 방은 하나만)
create or replace function public.messenger_open_direct(member uuid, other uuid)
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare
  key text;
  room uuid;
begin
  perform public.messenger_assert_staff(member);
  if other is null or other = member or not public.messenger_is_staff(other) then
    raise exception 'invalid';
  end if;
  key := least(member::text, other::text) || ':' || greatest(member::text, other::text);
  insert into public.messenger_rooms (kind, direct_key, created_by) values ('direct', key, member)
  on conflict (direct_key) do nothing;
  select id into room from public.messenger_rooms where direct_key = key;
  insert into public.messenger_room_members (room_id, user_id) values (room, member), (room, other)
  on conflict (room_id, user_id) do nothing;
  return room;
end;
$$;

-- 4-7. 그룹 방 이름 변경·초대·나가기
create or replace function public.messenger_rename_room(member uuid, room uuid, room_name text)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.messenger_assert_member(member, room);
  room_name := btrim(coalesce(room_name, ''));
  if char_length(room_name) not between 1 and 40
     or not exists (select 1 from public.messenger_rooms where id = room and kind = 'group') then
    raise exception 'invalid';
  end if;
  update public.messenger_rooms set name = room_name where id = room and name is distinct from room_name;
end;
$$;

create or replace function public.messenger_add_members(member uuid, room uuid, members uuid[])
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.messenger_assert_member(member, room);
  if not exists (select 1 from public.messenger_rooms where id = room and kind = 'group')
     or cardinality(coalesce(members, '{}')) = 0
     or exists (select 1 from unnest(members) x where not public.messenger_is_staff(x)) then
    raise exception 'invalid';
  end if;
  insert into public.messenger_room_members as o (room_id, user_id)
  select room, x from (select distinct x from unnest(members) x) d
  on conflict (room_id, user_id) do update set joined_at = now(), left_at = null where o.left_at is not null;
end;
$$;

create or replace function public.messenger_leave_room(member uuid, room uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.messenger_assert_member(member, room);
  if not exists (select 1 from public.messenger_rooms where id = room and kind = 'group') then
    raise exception 'invalid';
  end if;
  update public.messenger_room_members set left_at = now() where room_id = room and user_id = member;
end;
$$;

-- 4-8. 개인 설정(상단 고정·알림 끄기). null 은 기존 값 유지
create or replace function public.messenger_set_setting(member uuid, room uuid, pin boolean, mute boolean)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.messenger_assert_member(member, room);
  insert into public.messenger_member_settings as s (room_id, user_id, pinned, muted)
  values (room, member, coalesce(pin, false), coalesce(mute, false))
  on conflict (room_id, user_id) do update
    set pinned = coalesce(pin, s.pinned), muted = coalesce(mute, s.muted), updated_at = now();
end;
$$;

-- 4-9. 메시지 조회: 참여 중인 방의, 참여 시각 이후 메시지만
create or replace function public.messenger_get_messages(member uuid, ids bigint[])
returns table (
  message_id bigint, room_id uuid, sender_id uuid, client_message_id uuid, body text,
  created_at timestamptz, edited_at timestamptz, deleted boolean,
  reply_to_id bigint, reply_visible boolean, reply_sender_id uuid, reply_body text, reply_deleted boolean,
  reactions jsonb
)
language plpgsql
security definer
set search_path = public
as $$
#variable_conflict use_column
begin
  perform public.messenger_assert_staff(member);
  return query
  select x.id, x.room_id, x.sender_id, x.client_message_id,
         case when x.deleted_at is null then x.body else '' end,
         x.created_at, x.edited_at, x.deleted_at is not null,
         x.reply_to_id,
         coalesce(rp.created_at >= m.joined_at, false),
         case when rp.created_at >= m.joined_at then rp.sender_id end,
         case when rp.created_at >= m.joined_at and rp.deleted_at is null then left(rp.body, 120) else '' end,
         coalesce(rp.deleted_at is not null, false),
         coalesce((
           select jsonb_agg(jsonb_build_object('reaction', g.reaction, 'user_ids', g.user_ids) order by g.first_at)
             from (
               select r.reaction, array_agg(r.user_id order by r.created_at) user_ids, min(r.created_at) first_at
                 from public.messenger_reactions r where r.message_id = x.id group by r.reaction
             ) g
         ), '[]'::jsonb)
    from public.messenger_messages x
    join public.messenger_room_members m
      on m.room_id = x.room_id and m.user_id = member and m.left_at is null and x.created_at >= m.joined_at
    left join public.messenger_messages rp on rp.id = x.reply_to_id
   where x.id = any (ids)
   order by x.id;
end;
$$;

-- 4-10. 이전 기록(무한 스크롤): before 보다 오래된 메시지 limit 개(최대 100)
create or replace function public.messenger_list_messages(member uuid, room uuid, before bigint, page_size integer)
returns setof bigint
language plpgsql
security definer
set search_path = public
as $$
declare
  joined timestamptz;
begin
  joined := public.messenger_assert_member(member, room);
  return query
  select x.id from public.messenger_messages x
   where x.room_id = room and x.created_at >= joined and (before is null or x.id < before)
   order by x.id desc
   limit least(greatest(coalesce(page_size, 50), 1), 100);
end;
$$;

-- 4-11. 메시지 보내기(같은 client_message_id 는 한 번만 저장)
create or replace function public.messenger_send_message(
  member uuid, room uuid, client_id uuid, message_body text, reply_to bigint
)
returns bigint
language plpgsql
security definer
set search_path = public
as $$
declare
  joined timestamptz;
  saved bigint;
begin
  joined := public.messenger_assert_member(member, room);
  message_body := btrim(coalesce(message_body, ''), E' \t\r\n');
  if client_id is null or char_length(message_body) not between 1 and 4000 then
    raise exception 'invalid';
  end if;
  if reply_to is not null and not exists (
    select 1 from public.messenger_messages
     where id = reply_to and room_id = room and created_at >= joined
  ) then
    raise exception 'invalid';
  end if;
  insert into public.messenger_messages (room_id, sender_id, client_message_id, body, reply_to_id)
  values (room, member, client_id, message_body, reply_to)
  on conflict (sender_id, client_message_id) do nothing
  returning id into saved;
  if saved is null then
    select id into saved from public.messenger_messages where sender_id = member and client_message_id = client_id;
  end if;
  return saved;
end;
$$;

-- 수정·삭제·반응 대상 확인: 참여 중인 방의 보이는 메시지만. 방 ID 를 돌려줍니다.
create or replace function public.messenger_visible_message(member uuid, message bigint)
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare
  room uuid;
begin
  perform public.messenger_assert_staff(member);
  select x.room_id into room
    from public.messenger_messages x
    join public.messenger_room_members m
      on m.room_id = x.room_id and m.user_id = member and m.left_at is null and x.created_at >= m.joined_at
   where x.id = message;
  if room is null then
    raise exception 'not_found';
  end if;
  return room;
end;
$$;

-- 4-12. 수정·삭제: 본인 메시지만. 삭제하면 본문을 비우고 반응을 지웁니다.
create or replace function public.messenger_edit_message(member uuid, message bigint, message_body text)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.messenger_visible_message(member, message);
  message_body := btrim(coalesce(message_body, ''), E' \t\r\n');
  if char_length(message_body) not between 1 and 4000 then
    raise exception 'invalid';
  end if;
  if not exists (select 1 from public.messenger_messages where id = message and sender_id = member) then
    raise exception 'forbidden';
  end if;
  if exists (select 1 from public.messenger_messages where id = message and deleted_at is not null) then
    raise exception 'invalid';
  end if;
  update public.messenger_messages set body = message_body, edited_at = now()
   where id = message and body is distinct from message_body;
end;
$$;

create or replace function public.messenger_delete_message(member uuid, message bigint)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.messenger_visible_message(member, message);
  if not exists (select 1 from public.messenger_messages where id = message and sender_id = member) then
    raise exception 'forbidden';
  end if;
  delete from public.messenger_reactions where message_id = message;
  update public.messenger_messages set body = '', deleted_at = now() where id = message and deleted_at is null;
end;
$$;

-- 4-13. 감정 반응: 같은 반응을 다시 누르면 취소. 반응이 남아 있으면 true
create or replace function public.messenger_toggle_reaction(member uuid, message bigint, reaction_key text)
returns boolean
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.messenger_visible_message(member, message);
  if reaction_key not in ('heart', 'thumbs_up', 'thumbs_down', 'laugh', 'exclamation', 'question')
     or exists (select 1 from public.messenger_messages where id = message and deleted_at is not null) then
    raise exception 'invalid';
  end if;
  delete from public.messenger_reactions where message_id = message and user_id = member and reaction = reaction_key;
  if found then
    return false;
  end if;
  insert into public.messenger_reactions (message_id, user_id, reaction) values (message, member, reaction_key);
  return true;
end;
$$;

-- 4-14. 읽음 처리: 앞으로만 움직입니다(이미 더 뒤까지 읽었으면 그대로)
create or replace function public.messenger_mark_read(member uuid, room uuid, message bigint)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  latest bigint;
begin
  perform public.messenger_assert_member(member, room);
  select max(id) into latest from public.messenger_messages where room_id = room;
  latest := least(coalesce(message, 0), coalesce(latest, 0));
  if latest <= 0 then
    return;
  end if;
  insert into public.messenger_read_states as s (room_id, user_id, last_read_message_id)
  values (room, member, latest)
  on conflict (room_id, user_id) do update
    set last_read_message_id = excluded.last_read_message_id, updated_at = now()
    where s.last_read_message_id < excluded.last_read_message_id;
end;
$$;

-- 4-15. 입력 중(6초 뒤 만료, 이벤트를 남기지 않음)
create or replace function public.messenger_set_typing(member uuid, room uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  perform public.messenger_assert_member(member, room);
  insert into public.messenger_typing (room_id, user_id, expires_at) values (room, member, now() + interval '6 seconds')
  on conflict (room_id, user_id) do update set expires_at = excluded.expires_at;
end;
$$;

-- 4-16. 동기화: cursor 이후 내 방의 이벤트와 입력 중 상태
-- 동시에 커밋된 트랜잭션의 순번 역전을 고려해, 최근 2초 안의 이벤트는 다음 동기화에서 한 번 더 보냅니다(화면은 중복을 걸러냄).
-- after < 0 이면 이벤트 없이 현재 cursor 만 돌려줍니다(처음 연결).
create or replace function public.messenger_sync(member uuid, after bigint, max_rows integer)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  lo bigint;
  hi bigint;
  rows_limit integer := least(greatest(coalesce(max_rows, 200), 1), 500);
  picked jsonb;
  picked_count integer;
  last_picked bigint;
  next_cursor bigint;
  typing jsonb;
begin
  perform public.messenger_assert_staff(member);
  if random() < 0.02 then
    delete from public.messenger_events where created_at < now() - interval '3 days';
    delete from public.messenger_typing where expires_at < now() - interval '1 minute';
  end if;
  select min(id), max(id) into lo, hi from public.messenger_events;
  hi := coalesce(hi, 0);
  if after is null or after < 0 then
    return jsonb_build_object(
      'cursor', coalesce((select max(id) from public.messenger_events where created_at < now() - interval '2 seconds'), 0),
      'reset', false, 'has_more', false, 'events', '[]'::jsonb, 'typing', '[]'::jsonb);
  end if;
  if after > hi or (lo is not null and after < lo - 1) then
    return jsonb_build_object('cursor', hi, 'reset', true, 'has_more', false, 'events', '[]'::jsonb, 'typing', '[]'::jsonb);
  end if;

  select coalesce(jsonb_agg(jsonb_build_object(
           'event_id', e.id, 'room_id', e.room_id, 'kind', e.kind, 'message_id', e.message_id, 'actor_id', e.actor_id)
           order by e.id), '[]'::jsonb),
         count(*), max(e.id)
    into picked, picked_count, last_picked
    from (
      select ev.* from public.messenger_events ev
        join public.messenger_room_members m on m.room_id = ev.room_id and m.user_id = member and m.left_at is null
       where ev.id > after
       order by ev.id
       limit rows_limit
    ) e;

  -- 다음 cursor: 2초보다 오래된 이벤트까지만 확정(가져간 범위 안에서)
  select max(id) into next_cursor from public.messenger_events
   where id > after
     and id <= case when picked_count >= rows_limit then last_picked else hi end
     and created_at < now() - interval '2 seconds';

  select coalesce(jsonb_agg(jsonb_build_object('room_id', t.room_id, 'user_id', t.user_id)), '[]'::jsonb) into typing
    from public.messenger_typing t
    join public.messenger_room_members m on m.room_id = t.room_id and m.user_id = member and m.left_at is null
   where t.expires_at > now() and t.user_id <> member;

  return jsonb_build_object(
    'cursor', coalesce(next_cursor, after), 'reset', false, 'has_more', picked_count >= rows_limit,
    'events', picked, 'typing', typing);
end;
$$;

-- 4-17. 방별 읽지 않은 메시지 수
create or replace function public.messenger_unread_counts(member uuid)
returns table (room_id uuid, unread_count integer, muted boolean)
language plpgsql
security definer
set search_path = public
as $$
#variable_conflict use_column
begin
  perform public.messenger_assert_staff(member);
  return query
  select m.room_id,
         (select count(*)::integer from public.messenger_messages x
           where x.room_id = m.room_id and x.created_at >= m.joined_at and x.deleted_at is null
             and x.sender_id is distinct from member and x.id > coalesce(rs.last_read_message_id, 0)),
         coalesce(s.muted, false)
    from public.messenger_room_members m
    left join public.messenger_read_states rs on rs.room_id = m.room_id and rs.user_id = member
    left join public.messenger_member_settings s on s.room_id = m.room_id and s.user_id = member
   where m.user_id = member and m.left_at is null;
end;
$$;

-- 5. 접근 제한
alter table public.messenger_rooms enable row level security;
alter table public.messenger_room_members enable row level security;
alter table public.messenger_messages enable row level security;
alter table public.messenger_read_states enable row level security;
alter table public.messenger_reactions enable row level security;
alter table public.messenger_member_settings enable row level security;
alter table public.messenger_typing enable row level security;
alter table public.messenger_events enable row level security;

revoke all on table public.messenger_rooms, public.messenger_room_members, public.messenger_messages,
  public.messenger_read_states, public.messenger_reactions, public.messenger_member_settings,
  public.messenger_typing, public.messenger_events
  from public, anon, authenticated, service_role;

-- 도우미·트리거 함수는 어디에도 열지 않습니다.
revoke all on function public.messenger_on_message() from public, anon, authenticated, service_role;
revoke all on function public.messenger_on_reaction() from public, anon, authenticated, service_role;
revoke all on function public.messenger_on_read() from public, anon, authenticated, service_role;
revoke all on function public.messenger_on_member_change() from public, anon, authenticated, service_role;
revoke all on function public.messenger_on_room_rename() from public, anon, authenticated, service_role;
revoke all on function public.messenger_is_staff(uuid) from public, anon, authenticated, service_role;
revoke all on function public.messenger_assert_staff(uuid) from public, anon, authenticated, service_role;
revoke all on function public.messenger_team_room() from public, anon, authenticated, service_role;
revoke all on function public.messenger_assert_member(uuid, uuid) from public, anon, authenticated, service_role;
revoke all on function public.messenger_visible_message(uuid, bigint) from public, anon, authenticated, service_role;

-- 백엔드(service_role)만 실행합니다.
do $$
declare
  fn text;
begin
  foreach fn in array array[
    'messenger_staff(uuid)',
    'messenger_profiles(uuid, uuid[])',
    'messenger_rooms_for(uuid)',
    'messenger_room_members(uuid, uuid)',
    'messenger_create_group(uuid, text, uuid[])',
    'messenger_open_direct(uuid, uuid)',
    'messenger_rename_room(uuid, uuid, text)',
    'messenger_add_members(uuid, uuid, uuid[])',
    'messenger_leave_room(uuid, uuid)',
    'messenger_set_setting(uuid, uuid, boolean, boolean)',
    'messenger_get_messages(uuid, bigint[])',
    'messenger_list_messages(uuid, uuid, bigint, integer)',
    'messenger_send_message(uuid, uuid, uuid, text, bigint)',
    'messenger_edit_message(uuid, bigint, text)',
    'messenger_delete_message(uuid, bigint)',
    'messenger_toggle_reaction(uuid, bigint, text)',
    'messenger_mark_read(uuid, uuid, bigint)',
    'messenger_set_typing(uuid, uuid)',
    'messenger_sync(uuid, bigint, integer)',
    'messenger_unread_counts(uuid)'
  ] loop
    execute format('revoke all on function public.%s from public, anon, authenticated', fn);
    execute format('grant execute on function public.%s to service_role', fn);
  end loop;
end;
$$;
