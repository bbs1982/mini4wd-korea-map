alter table public.profiles add column if not exists region text;
alter table public.profiles add column if not exists phone text;
alter table public.profiles add column if not exists agree_terms boolean not null default false;
alter table public.profiles add column if not exists agree_privacy boolean not null default false;
alter table public.profiles add column if not exists phone_verified boolean not null default false;
alter table public.profiles add column if not exists withdrawn_at timestamptz;
create unique index if not exists profiles_nickname_lower_uniq on public.profiles (lower(trim(nickname))) where nickname is not null;
create table if not exists public.teams (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(name) between 1 and 30),
  intro text check (intro is null or char_length(intro) <= 500),
  region text,
  leader_id uuid not null references public.profiles(id),
  join_type text not null default 'open' check (join_type in ('open','approval')),
  created_at timestamptz not null default now()
);
create unique index if not exists teams_name_lower_uniq on public.teams (lower(trim(name)));
create table if not exists public.team_members (
  team_id uuid not null references public.teams(id) on delete cascade,
  user_id uuid not null references public.profiles(id) on delete cascade,
  role text not null default 'member' check (role in ('leader','member')),
  status text not null default 'approved' check (status in ('pending','approved')),
  created_at timestamptz not null default now(),
  primary key (team_id, user_id)
);
alter table public.teams enable row level security;
alter table public.team_members enable row level security;
grant select, insert, update, delete on public.teams, public.team_members to anon, authenticated;
drop policy if exists teams_read on public.teams;
drop policy if exists teams_insert on public.teams;
drop policy if exists teams_update on public.teams;
drop policy if exists teams_delete on public.teams;
create policy teams_read on public.teams for select to anon, authenticated using (true);
create policy teams_insert on public.teams for insert to authenticated with check (leader_id = auth.uid());
create policy teams_update on public.teams for update to authenticated using (leader_id = auth.uid() or public.is_admin()) with check (leader_id = auth.uid() or public.is_admin());
create policy teams_delete on public.teams for delete to authenticated using (leader_id = auth.uid() or public.is_admin());
drop policy if exists team_members_read on public.team_members;
drop policy if exists team_members_insert on public.team_members;
drop policy if exists team_members_update on public.team_members;
drop policy if exists team_members_delete on public.team_members;
create policy team_members_read on public.team_members for select to anon, authenticated using (true);
create policy team_members_insert on public.team_members for insert to authenticated with check (user_id = auth.uid());
create policy team_members_update on public.team_members for update to authenticated using (exists(select 1 from public.teams t where t.id = team_id and t.leader_id = auth.uid()) or public.is_admin());
create policy team_members_delete on public.team_members for delete to authenticated using (user_id = auth.uid() or exists(select 1 from public.teams t where t.id = team_id and t.leader_id = auth.uid()) or public.is_admin());
select 'ok' as result;
