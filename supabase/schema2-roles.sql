-- 2단계: 회원·권한 분리
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text,
  nickname text check (nickname is null or char_length(nickname) between 1 and 20),
  role text not null default 'member' check (role in ('member','operator','admin')),
  created_at timestamptz not null default now()
);
create table if not exists public.operator_places (
  user_id uuid not null references public.profiles(id) on delete cascade,
  place_id text not null check (char_length(place_id) <= 64),
  created_at timestamptz not null default now(),
  primary key (user_id, place_id)
);
create table if not exists public.audit_log (
  id uuid primary key default gen_random_uuid(),
  actor uuid references public.profiles(id) on delete set null,
  action text not null check (char_length(action) <= 60),
  target text check (target is null or char_length(target) <= 120),
  detail jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create or replace function public.is_admin() returns boolean
language sql security definer set search_path = public stable as
$$ select exists(select 1 from public.profiles where id = auth.uid() and role = 'admin') $$;
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as
$$ begin insert into public.profiles(id,email) values(new.id,new.email) on conflict (id) do nothing; return new; end $$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users for each row execute function public.handle_new_user();
alter table public.profiles enable row level security;
alter table public.operator_places enable row level security;
alter table public.audit_log enable row level security;
grant select, update on public.profiles to authenticated;
grant select on public.operator_places to authenticated;
grant select, insert on public.audit_log to authenticated;
grant select, insert on public.reviews, public.posts to authenticated;
grant insert on public.tips, public.reports, public.claims to authenticated;
grant select, insert on public.place_edits to authenticated;
drop policy if exists profiles_own_read on public.profiles;
drop policy if exists profiles_own_update on public.profiles;
drop policy if exists profiles_admin_all on public.profiles;
create policy profiles_own_read on public.profiles for select to authenticated using (id = auth.uid() or public.is_admin());
create policy profiles_own_update on public.profiles for update to authenticated using (id = auth.uid()) with check (id = auth.uid() and role = (select role from public.profiles where id = auth.uid()));
create policy profiles_admin_all on public.profiles for all to authenticated using (public.is_admin()) with check (public.is_admin());
drop policy if exists operator_places_read on public.operator_places;
drop policy if exists operator_places_admin_all on public.operator_places;
create policy operator_places_read on public.operator_places for select to authenticated using (user_id = auth.uid() or public.is_admin());
create policy operator_places_admin_all on public.operator_places for all to authenticated using (public.is_admin()) with check (public.is_admin());
drop policy if exists audit_read on public.audit_log;
drop policy if exists audit_insert on public.audit_log;
create policy audit_read on public.audit_log for select to authenticated using (public.is_admin());
create policy audit_insert on public.audit_log for insert to authenticated with check (actor = auth.uid());
-- 기존 관리자 정책: 로그인한 누구나 -> admin 역할만
drop policy if exists reviews_admin_all on public.reviews;
drop policy if exists posts_admin_all on public.posts;
drop policy if exists tips_admin_all on public.tips;
drop policy if exists reports_admin_all on public.reports;
drop policy if exists claims_admin_all on public.claims;
drop policy if exists place_edits_admin_all on public.place_edits;
create policy reviews_admin_all on public.reviews for all to authenticated using (public.is_admin()) with check (public.is_admin());
create policy posts_admin_all on public.posts for all to authenticated using (public.is_admin()) with check (public.is_admin());
create policy tips_admin_all on public.tips for all to authenticated using (public.is_admin()) with check (public.is_admin());
create policy reports_admin_all on public.reports for all to authenticated using (public.is_admin()) with check (public.is_admin());
create policy claims_admin_all on public.claims for all to authenticated using (public.is_admin()) with check (public.is_admin());
create policy place_edits_admin_all on public.place_edits for all to authenticated using (public.is_admin()) with check (public.is_admin());
-- 로그인 회원도 후기/글 읽기·쓰기, 제보·인증요청 가능
drop policy if exists reviews_member_read on public.reviews;
drop policy if exists reviews_member_insert on public.reviews;
drop policy if exists posts_member_read on public.posts;
drop policy if exists posts_member_insert on public.posts;
drop policy if exists tips_member_insert on public.tips;
drop policy if exists reports_member_insert on public.reports;
drop policy if exists claims_member_insert on public.claims;
drop policy if exists place_edits_member_read on public.place_edits;
drop policy if exists place_edits_member_insert on public.place_edits;
create policy reviews_member_read on public.reviews for select to authenticated using (status = 'approved');
create policy reviews_member_insert on public.reviews for insert to authenticated with check (status = 'approved');
create policy posts_member_read on public.posts for select to authenticated using (status = 'approved');
create policy posts_member_insert on public.posts for insert to authenticated with check (status = 'approved');
create policy tips_member_insert on public.tips for insert to authenticated with check (status = 'pending');
create policy reports_member_insert on public.reports for insert to authenticated with check (status = 'pending');
create policy claims_member_insert on public.claims for insert to authenticated with check (status = 'pending');
create policy place_edits_member_read on public.place_edits for select to authenticated using (status = 'approved');
create policy place_edits_member_insert on public.place_edits for insert to authenticated with check (status = 'pending');
