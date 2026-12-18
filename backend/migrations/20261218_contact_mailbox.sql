-- 헤이무강 CEO 만수 우편함: 홈페이지 문의 저장용 테이블과 비공개 첨부파일 버킷
-- Supabase Dashboard > SQL Editor 에서 한 번 실행하세요.
-- 여러 번 실행해도 안전하며(if not exists / on conflict do nothing), 기존 테이블·데이터를 지우거나 초기화하지 않습니다.
--
-- 접근 원칙
-- - 두 테이블 모두 RLS 를 켜고 anon·authenticated 용 정책을 만들지 않습니다. => 브라우저(공개 키)로는 읽기·쓰기 불가
-- - FastAPI 백엔드만 service_role 키로 접근하며(RLS 우회), 관리자 여부는 백엔드 require_admin 에서 검증합니다.
-- - 첨부파일 버킷은 public = false 이고 storage.objects 에 이 버킷용 정책을 만들지 않습니다. => service_role 만 접근

-- 1. 문의 본문
create table if not exists public.contact_messages (
  id uuid primary key default gen_random_uuid(),
  sender_email text not null check (char_length(sender_email) between 3 and 254),
  subject text not null check (char_length(subject) between 1 and 300),
  message text not null check (char_length(message) between 1 and 5000),
  source text not null default 'website' check (source in ('website')),
  -- 같은 문의(보낸 사람+본문+첨부+10분 구간)의 중복 저장·발송을 막는 키
  dedupe_key text not null unique,
  delivery_status text not null default 'pending'
    check (delivery_status in ('pending', 'sent', 'failed')),
  resend_email_id text,
  is_read boolean not null default false,
  read_at timestamptz,
  created_at timestamptz not null default now()
);

create index if not exists contact_messages_created_at_idx
  on public.contact_messages (created_at desc);
create index if not exists contact_messages_unread_idx
  on public.contact_messages (created_at desc) where is_read = false;

-- 2. 첨부파일 메타데이터(파일 자체는 Storage 비공개 버킷에 저장)
create table if not exists public.contact_attachments (
  id uuid primary key default gen_random_uuid(),
  message_id uuid not null references public.contact_messages (id) on delete cascade,
  file_name text not null check (char_length(file_name) between 1 and 255),
  content_type text not null,
  size_bytes integer not null check (size_bytes > 0 and size_bytes <= 3145728),
  storage_path text not null unique,
  created_at timestamptz not null default now()
);

create index if not exists contact_attachments_message_id_idx
  on public.contact_attachments (message_id);

-- 3. RLS 와 권한
alter table public.contact_messages enable row level security;
alter table public.contact_attachments enable row level security;

revoke all on table public.contact_messages from public, anon, authenticated;
revoke all on table public.contact_attachments from public, anon, authenticated;

grant usage on schema public to service_role;
grant select, insert, update on table public.contact_messages to service_role;
grant select, insert on table public.contact_attachments to service_role;

-- 4. 비공개 첨부파일 버킷(파일당 3MB)
insert into storage.buckets (id, name, public, file_size_limit)
values ('contact-attachments', 'contact-attachments', false, 3145728)
on conflict (id) do nothing;
