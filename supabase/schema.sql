-- 전국 타미야 미니카 지도 서버 스키마 (Supabase / PostgreSQL)
-- 사용법: Supabase 대시보드 > SQL Editor에 이 파일 전체를 붙여넣고 Run.
-- 자세한 단계는 저장소 루트의 SERVER.md 참고.
--
-- 설계 원칙
--  * 후기/게시판 글은 누구나 읽고 쓸 수 있지만 status='approved'인 것만 공개됩니다.
--    (스팸이 심해지면 클라이언트 기본값을 'pending'으로 바꾸고 승인 후 공개로 전환)
--  * 제보/신고/인증요청에는 전화번호·사업자등록번호가 들어가므로
--    익명 사용자는 "넣기"만 가능하고 "읽기"는 불가능합니다.
--  * 운영자 수정(place_edits)은 관리자 승인(status='approved') 후에만 공개됩니다.
--  * 관리자(authenticated)는 전부 가능합니다. 단, 아무나 가입할 수 있으면
--    아무나 관리자가 되므로 Authentication에서 공개 가입을 반드시 꺼야 합니다.

create extension if not exists pgcrypto;

-- 후기
create table if not exists public.reviews (
  id uuid primary key default gen_random_uuid(),
  place_id text not null check (char_length(place_id) <= 64),
  nickname text not null check (char_length(nickname) between 1 and 20),
  stars int not null check (stars between 1 and 5),
  body text not null check (char_length(body) between 1 and 500),
  status text not null default 'approved' check (status in ('pending','approved','hidden')),
  created_at timestamptz not null default now()
);

-- 팀 게시판
create table if not exists public.posts (
  id uuid primary key default gen_random_uuid(),
  nickname text not null check (char_length(nickname) between 1 and 20),
  team text not null check (char_length(team) between 1 and 30),
  category text not null check (category in ('news','race','trip','join')),
  title text not null check (char_length(title) between 1 and 60),
  body text not null check (char_length(body) between 1 and 2000),
  photo_data text check (photo_data is null or char_length(photo_data) <= 400000),
  status text not null default 'approved' check (status in ('pending','approved','hidden')),
  created_at timestamptz not null default now()
);

-- 새 장소 제보 (개인정보 없음, 그래도 읽기는 관리자만)
create table if not exists public.tips (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(name) between 1 and 100),
  address text not null check (char_length(address) between 1 and 200),
  memo text check (memo is null or char_length(memo) <= 1000),
  status text not null default 'pending' check (status in ('pending','approved','rejected')),
  created_at timestamptz not null default now()
);

-- 폐업·정보 오류 신고
create table if not exists public.reports (
  id uuid primary key default gen_random_uuid(),
  place_id text not null check (char_length(place_id) <= 64),
  reason text not null check (reason in ('closed','moved','wrong')),
  memo text check (memo is null or char_length(memo) <= 1000),
  status text not null default 'pending' check (status in ('pending','approved','rejected')),
  created_at timestamptz not null default now()
);

-- 운영자 인증 요청 / 신규 장소 등록 요청 (전화·사업자번호 포함: 읽기 금지)
create table if not exists public.claims (
  id uuid primary key default gen_random_uuid(),
  kind text not null check (kind in ('existing','new')),
  place_id text check (place_id is null or char_length(place_id) <= 64),
  name text not null check (char_length(name) between 1 and 50),
  phone text check (phone is null or char_length(phone) <= 30),
  email text check (email is null or char_length(email) <= 120),
  biz_no text check (biz_no is null or char_length(biz_no) <= 20),
  note text check (note is null or char_length(note) <= 1000),
  payload jsonb not null default '{}'::jsonb,
  status text not null default 'pending' check (status in ('pending','approved','rejected')),
  created_at timestamptz not null default now()
);

-- 운영자 정보 수정 (승인 후 공개)
create table if not exists public.place_edits (
  id uuid primary key default gen_random_uuid(),
  place_id text not null check (char_length(place_id) <= 64),
  payload jsonb not null default '{}'::jsonb,
  status text not null default 'pending' check (status in ('pending','approved','rejected')),
  created_at timestamptz not null default now()
);

create index if not exists reviews_place_idx on public.reviews (place_id, created_at);
create index if not exists posts_created_idx on public.posts (created_at);
create index if not exists place_edits_place_idx on public.place_edits (place_id, created_at);

-- RLS 켜기
alter table public.reviews enable row level security;
alter table public.posts enable row level security;
alter table public.tips enable row level security;
alter table public.reports enable row level security;
alter table public.claims enable row level security;
alter table public.place_edits enable row level security;

-- 권한: 익명은 필요한 것만, 로그인한 관리자(authenticated)는 전부
grant select, insert on public.reviews, public.posts to anon;
grant insert on public.tips, public.reports, public.claims to anon;
grant select, insert on public.place_edits to anon;
grant all on public.reviews, public.posts, public.tips, public.reports, public.claims, public.place_edits to authenticated;

-- 정책 (다시 실행해도 되도록 먼저 지움)
drop policy if exists reviews_public_read on public.reviews;
drop policy if exists reviews_public_insert on public.reviews;
drop policy if exists reviews_admin_all on public.reviews;
create policy reviews_public_read on public.reviews for select to anon using (status = 'approved');
create policy reviews_public_insert on public.reviews for insert to anon with check (status = 'approved');
create policy reviews_admin_all on public.reviews for all to authenticated using (true) with check (true);

drop policy if exists posts_public_read on public.posts;
drop policy if exists posts_public_insert on public.posts;
drop policy if exists posts_admin_all on public.posts;
create policy posts_public_read on public.posts for select to anon using (status = 'approved');
create policy posts_public_insert on public.posts for insert to anon with check (status = 'approved');
create policy posts_admin_all on public.posts for all to authenticated using (true) with check (true);

drop policy if exists tips_public_insert on public.tips;
drop policy if exists tips_admin_all on public.tips;
create policy tips_public_insert on public.tips for insert to anon with check (status = 'pending');
create policy tips_admin_all on public.tips for all to authenticated using (true) with check (true);

drop policy if exists reports_public_insert on public.reports;
drop policy if exists reports_admin_all on public.reports;
create policy reports_public_insert on public.reports for insert to anon with check (status = 'pending');
create policy reports_admin_all on public.reports for all to authenticated using (true) with check (true);

drop policy if exists claims_public_insert on public.claims;
drop policy if exists claims_admin_all on public.claims;
create policy claims_public_insert on public.claims for insert to anon with check (status = 'pending');
create policy claims_admin_all on public.claims for all to authenticated using (true) with check (true);

drop policy if exists place_edits_public_read on public.place_edits;
drop policy if exists place_edits_public_insert on public.place_edits;
drop policy if exists place_edits_admin_all on public.place_edits;
create policy place_edits_public_read on public.place_edits for select to anon using (status = 'approved');
create policy place_edits_public_insert on public.place_edits for insert to anon with check (status = 'pending');
create policy place_edits_admin_all on public.place_edits for all to authenticated using (true) with check (true);
