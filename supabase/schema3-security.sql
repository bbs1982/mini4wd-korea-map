-- 3단계 긴급 보안: profiles 보장, 권한 축소, 운영자 연결
alter table public.profiles add column if not exists email text;
alter table public.profiles add column if not exists nickname text;
alter table public.profiles add column if not exists role text not null default 'member';
alter table public.claims add column if not exists user_id uuid references public.profiles(id) on delete set null;
alter table public.place_edits add column if not exists author_id uuid references public.profiles(id) on delete set null;
create table if not exists public.hidden_places (
  place_id text primary key,
  hidden boolean not null default true,
  updated_at timestamptz not null default now()
);
alter table public.hidden_places enable row level security;
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as
$$ begin insert into public.profiles(id,email,nickname) values(new.id,new.email,new.raw_user_meta_data->>'nickname') on conflict (id) do update set email=excluded.email; return new; end $$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users for each row execute function public.handle_new_user();
insert into public.profiles(id,email,nickname) select id,email,raw_user_meta_data->>'nickname' from auth.users on conflict (id) do nothing;
revoke all on public.reviews, public.posts, public.tips, public.reports, public.claims, public.place_edits, public.profiles, public.operator_places, public.audit_log, public.hidden_places from anon, authenticated;
grant select, insert on public.reviews, public.posts to anon, authenticated;
grant insert on public.tips, public.reports, public.claims to anon, authenticated;
grant select, insert on public.place_edits to anon, authenticated;
grant select, update on public.profiles to authenticated;
grant select, insert, update, delete on public.operator_places to authenticated;
grant select, insert on public.audit_log to authenticated;
grant select on public.hidden_places to anon, authenticated;
grant insert, update, delete on public.hidden_places to authenticated;
grant update, delete on public.reviews, public.posts, public.tips, public.reports, public.claims, public.place_edits to authenticated;
drop policy if exists hidden_read on public.hidden_places;
drop policy if exists hidden_admin_all on public.hidden_places;
create policy hidden_read on public.hidden_places for select to anon, authenticated using (true);
create policy hidden_admin_all on public.hidden_places for all to authenticated using (public.is_admin()) with check (public.is_admin());
