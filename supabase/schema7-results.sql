-- 7단계: 대회 결과 리포트 + 타임어택 보드
-- 사용법: Supabase 대시보드 > SQL Editor에 이 파일 전체를 붙여넣고 Run.
-- 기존 데이터는 삭제하지 않습니다. 여러 번 실행해도 안전합니다.
-- 공개 정보는 닉네임만 저장합니다(실명·연락처 컬럼 없음).

create extension if not exists pgcrypto;

-- 해당 장소 운영자인지 확인 (operator_places 기준)
create or replace function public.is_operator(pid text) returns boolean
language sql security definer set search_path = public stable as
$$ select exists(select 1 from public.operator_places where user_id = auth.uid() and place_id = pid) $$;

-- 대회 결과 (1~3위 + 머신 스펙)
create table if not exists public.results (
  id uuid primary key default gen_random_uuid(),
  place_id text not null check (char_length(place_id) <= 64),
  race_date date not null,
  class_name text check (class_name is null or char_length(class_name) <= 40),
  title text check (title is null or char_length(title) <= 80),
  rank int not null check (rank between 1 and 3),
  nickname text not null check (char_length(nickname) between 1 and 20),
  body text check (body is null or char_length(body) <= 40),
  chassis text check (chassis is null or char_length(chassis) <= 40),
  motor text check (motor is null or char_length(motor) <= 40),
  gear text check (gear is null or char_length(gear) <= 20),
  tire text check (tire is null or char_length(tire) <= 40),
  author_id uuid references public.profiles(id) on delete set null,
  status text not null default 'approved' check (status in ('approved','hidden')),
  created_at timestamptz not null default now()
);
create index if not exists results_place_idx on public.results(place_id, race_date desc);
create index if not exists results_date_idx on public.results(race_date desc);

-- 타임어택 보드 (장소별 최속 기록)
create table if not exists public.timeattack (
  id uuid primary key default gen_random_uuid(),
  place_id text not null check (char_length(place_id) <= 64),
  layout text check (layout is null or char_length(layout) <= 60),
  class_name text check (class_name is null or char_length(class_name) <= 40),
  nickname text not null check (char_length(nickname) between 1 and 20),
  time_ms int not null check (time_ms > 0 and time_ms < 3600000),
  author_id uuid references public.profiles(id) on delete set null,
  status text not null default 'approved' check (status in ('approved','hidden')),
  created_at timestamptz not null default now()
);
create index if not exists timeattack_place_idx on public.timeattack(place_id, time_ms);

alter table public.results enable row level security;
alter table public.timeattack enable row level security;

revoke all on public.results, public.timeattack from anon, authenticated;
grant select on public.results, public.timeattack to anon, authenticated;
grant insert, update, delete on public.results, public.timeattack to authenticated;

do $$
declare pol record;
begin
  for pol in select policyname, tablename from pg_policies
             where schemaname = 'public' and tablename in ('results','timeattack')
  loop
    execute format('drop policy if exists %I on public.%I', pol.policyname, pol.tablename);
  end loop;
end $$;

-- results: 공개 읽기 / 해당 장소 운영자 또는 관리자만 쓰기·수정·삭제
create policy results_read on public.results for select to anon, authenticated
  using (status = 'approved' or public.is_admin());
create policy results_insert on public.results for insert to authenticated
  with check ((public.is_operator(place_id) or public.is_admin()) and (author_id = auth.uid() or public.is_admin()));
create policy results_update on public.results for update to authenticated
  using (public.is_operator(place_id) or public.is_admin())
  with check (public.is_operator(place_id) or public.is_admin());
create policy results_delete on public.results for delete to authenticated
  using (public.is_operator(place_id) or public.is_admin());

-- timeattack: 공개 읽기 / 해당 장소 운영자 또는 관리자만 쓰기·수정·삭제
create policy timeattack_read on public.timeattack for select to anon, authenticated
  using (status = 'approved' or public.is_admin());
create policy timeattack_insert on public.timeattack for insert to authenticated
  with check ((public.is_operator(place_id) or public.is_admin()) and (author_id = auth.uid() or public.is_admin()));
create policy timeattack_update on public.timeattack for update to authenticated
  using (public.is_operator(place_id) or public.is_admin())
  with check (public.is_operator(place_id) or public.is_admin());
create policy timeattack_delete on public.timeattack for delete to authenticated
  using (public.is_operator(place_id) or public.is_admin());

select 'ok' as result;
