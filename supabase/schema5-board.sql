-- 5단계 게시판 개선: 댓글·답글, 좋아요, 본인 글 수정/삭제, 비회원 글쓰기 제한
-- 사용법: Supabase 대시보드 > SQL Editor에 이 파일 전체를 붙여넣고 Run.
-- 기존 데이터는 삭제하지 않습니다. 여러 번 실행해도 안전합니다.

create extension if not exists pgcrypto;

-- 게시글 작성자 연결 + 새 분류 + 사진 여러 장(JSON 배열 문자열) 허용
alter table public.posts add column if not exists author_id uuid references public.profiles(id) on delete set null;
alter table public.posts drop constraint if exists posts_category_check;
alter table public.posts add constraint posts_category_check
  check (category in ('news','race','trip','join','info','qna','used','free'));
alter table public.posts drop constraint if exists posts_photo_data_check;
alter table public.posts add constraint posts_photo_data_check
  check (photo_data is null or char_length(photo_data) <= 2000000);
create index if not exists posts_author_idx on public.posts(author_id);
create index if not exists posts_created_idx on public.posts(created_at desc);

-- 댓글 / 답글
create table if not exists public.comments (
  id uuid primary key default gen_random_uuid(),
  post_id uuid not null references public.posts(id) on delete cascade,
  parent_id uuid references public.comments(id) on delete cascade,
  author_id uuid not null references public.profiles(id) on delete cascade,
  nickname text not null check (char_length(nickname) between 1 and 20),
  body text not null check (char_length(body) between 1 and 1000),
  status text not null default 'approved' check (status in ('pending','approved','hidden')),
  created_at timestamptz not null default now()
);
create index if not exists comments_post_idx on public.comments(post_id, created_at);

-- 좋아요 (회원당 글 1개 = 중복 방지)
create table if not exists public.post_likes (
  post_id uuid not null references public.posts(id) on delete cascade,
  user_id uuid not null references public.profiles(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (post_id, user_id)
);

alter table public.posts enable row level security;
alter table public.comments enable row level security;
alter table public.post_likes enable row level security;

-- 권한: 읽기는 누구나, 쓰기는 로그인 회원 본인만
revoke all on public.posts, public.comments, public.post_likes from anon, authenticated;
grant select on public.posts, public.comments, public.post_likes to anon, authenticated;
grant insert, update, delete on public.posts, public.comments to authenticated;
grant insert, delete on public.post_likes to authenticated;

-- 기존 posts 정책 정리 후 재생성 (익명 글쓰기 차단)
do $$
declare pol record;
begin
  for pol in select policyname, tablename from pg_policies
             where schemaname = 'public' and tablename in ('posts','comments','post_likes')
  loop
    execute format('drop policy if exists %I on public.%I', pol.policyname, pol.tablename);
  end loop;
end $$;

-- posts: 공개 글 읽기 / 회원 본인 글쓰기 / 본인 또는 관리자 수정·삭제
create policy posts_read on public.posts for select to anon, authenticated
  using (status = 'approved' or author_id = auth.uid() or public.is_admin());
create policy posts_insert on public.posts for insert to authenticated
  with check (author_id = auth.uid());
create policy posts_update on public.posts for update to authenticated
  using (author_id = auth.uid() or public.is_admin())
  with check (author_id = auth.uid() or public.is_admin());
create policy posts_delete on public.posts for delete to authenticated
  using (author_id = auth.uid() or public.is_admin());

-- comments: 공개 댓글 읽기 / 회원 본인 댓글·답글 / 본인 또는 관리자 수정·삭제
create policy comments_read on public.comments for select to anon, authenticated
  using (status = 'approved' or author_id = auth.uid() or public.is_admin());
create policy comments_insert on public.comments for insert to authenticated
  with check (author_id = auth.uid());
create policy comments_update on public.comments for update to authenticated
  using (author_id = auth.uid() or public.is_admin())
  with check (author_id = auth.uid() or public.is_admin());
create policy comments_delete on public.comments for delete to authenticated
  using (author_id = auth.uid() or public.is_admin());

-- post_likes: 수 공개 / 본인 좋아요만 추가·취소
create policy post_likes_read on public.post_likes for select to anon, authenticated
  using (true);
create policy post_likes_insert on public.post_likes for insert to authenticated
  with check (user_id = auth.uid());
create policy post_likes_delete on public.post_likes for delete to authenticated
  using (user_id = auth.uid());

select 'ok' as result;
