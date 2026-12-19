create table if not exists public.teams (id uuid primary key default gen_random_uuid(), name text, leader_id uuid, region text, intro text, logo_data text, created_at timestamptz default now());
alter table public.teams add column if not exists leader_id uuid;
alter table public.teams add column if not exists region text;
alter table public.teams add column if not exists intro text;
create table if not exists public.team_members (team_id uuid references public.teams(id) on delete cascade, user_id uuid, role text default 'member', status text default 'pending', nickname text, created_at timestamptz default now(), primary key(team_id,user_id));
alter table public.team_members add column if not exists status text default 'pending';
alter table public.team_members add column if not exists role text default 'member';
-- 8단계: 팀 가입 승인 + 팀원 닉네임 + 팀 공지 고정
-- 사용법: Supabase 대시보드 > SQL Editor에 이 파일 전체를 붙여넣고 Run.
-- 기존 데이터는 삭제하지 않습니다. 여러 번 실행해도 안전합니다.

create extension if not exists pgcrypto;

-- 팀 로고 / 팀원 표시 이름 / 공지 고정
alter table public.teams add column if not exists logo_data text;
alter table public.team_members add column if not exists nickname text
  check (nickname is null or char_length(nickname) between 1 and 20);
alter table public.posts add column if not exists pinned boolean not null default false;
create index if not exists posts_pinned_idx on public.posts(team, pinned, created_at desc);
create index if not exists team_members_team_status_idx on public.team_members(team_id, status);

-- 게시글 분류에 건의하기(suggest) 포함 (기존 글 영향 없음)
alter table public.posts drop constraint if exists posts_category_check;
alter table public.posts add constraint posts_category_check
  check (category in ('news','race','trip','join','info','qna','used','free','suggest'));

alter table public.teams enable row level security;
alter table public.team_members enable row level security;

-- 팀: 읽기 공개 / 생성은 본인이 팀장일 때 / 수정·삭제는 팀장 또는 관리자
drop policy if exists teams_read on public.teams;
drop policy if exists teams_insert on public.teams;
drop policy if exists teams_update on public.teams;
drop policy if exists teams_delete on public.teams;
create policy teams_read on public.teams for select to anon, authenticated using (true);
create policy teams_insert on public.teams for insert to authenticated
  with check (leader_id = auth.uid());
create policy teams_update on public.teams for update to authenticated
  using (leader_id = auth.uid() or public.is_admin())
  with check (leader_id = auth.uid() or public.is_admin());
create policy teams_delete on public.teams for delete to authenticated
  using (leader_id = auth.uid() or public.is_admin());

-- 팀원: 읽기 공개(팀원 수·목록) /
-- 가입 신청은 본인 pending만, 팀장 본인 행은 해당 팀 팀장일 때만 approved 가능 (자기 승인 방지) /
-- 승인·역할 변경은 팀장 또는 관리자만 / 탈퇴는 본인, 강퇴·거절은 팀장 또는 관리자
drop policy if exists team_members_read on public.team_members;
drop policy if exists team_members_insert on public.team_members;
drop policy if exists team_members_update on public.team_members;
drop policy if exists team_members_delete on public.team_members;
create policy team_members_read on public.team_members for select to anon, authenticated using (true);
create policy team_members_insert on public.team_members for insert to authenticated
  with check (
    user_id = auth.uid()
    and (
      (role = 'member' and status = 'pending')
      or (role = 'leader' and status = 'approved'
          and exists(select 1 from public.teams t where t.id = team_id and t.leader_id = auth.uid()))
    )
  );
create policy team_members_update on public.team_members for update to authenticated
  using (exists(select 1 from public.teams t where t.id = team_id and t.leader_id = auth.uid()) or public.is_admin())
  with check (exists(select 1 from public.teams t where t.id = team_id and t.leader_id = auth.uid()) or public.is_admin());
create policy team_members_delete on public.team_members for delete to authenticated
  using (user_id = auth.uid()
         or exists(select 1 from public.teams t where t.id = team_id and t.leader_id = auth.uid())
         or public.is_admin());

-- 공지 고정(pinned) 변경은 해당 팀 팀장 또는 관리자만:
-- posts 수정 정책은 본인/관리자이므로, 팀장이 남의 글을 고정할 수 있게 별도 정책 추가
-- (고정 외 필드 변경은 아래 트리거가 차단)
drop policy if exists posts_pin_update on public.posts;
create policy posts_pin_update on public.posts for update to authenticated
  using (exists(select 1 from public.teams t where t.name = posts.team and t.leader_id = auth.uid()) or public.is_admin())
  with check (exists(select 1 from public.teams t where t.name = posts.team and t.leader_id = auth.uid()) or public.is_admin());

-- 기존 팀원 닉네임 채우기 (프로필 닉네임 복사, 개인정보 아님)
update public.team_members tm set nickname = left(pr.nickname, 20)
from public.profiles pr
where pr.id = tm.user_id and tm.nickname is null and pr.nickname is not null;

-- 팀장 고정 정책이 남의 글 본문 수정으로 악용되지 않게: 본인/관리자가 아니면 pinned 외 변경 차단
create or replace function public.posts_pin_guard() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is not null and old.author_id is distinct from auth.uid() and not public.is_admin() then
    if new.nickname is distinct from old.nickname
       or new.team is distinct from old.team
       or new.category is distinct from old.category
       or new.title is distinct from old.title
       or new.body is distinct from old.body
       or new.photo_data is distinct from old.photo_data
       or new.status is distinct from old.status
       or new.author_id is distinct from old.author_id then
      raise exception 'only pinned can be changed by team leader';
    end if;
  end if;
  return new;
end $$;
drop trigger if exists posts_pin_guard_trg on public.posts;
create trigger posts_pin_guard_trg before update on public.posts
  for each row execute function public.posts_pin_guard();

select 'ok' as result;
