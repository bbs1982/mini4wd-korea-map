-- 보안 수정 2차 (2026-12-21 대장 일괄 승인 #36)
-- 1) 체크인 공개 읽기 차단: 본인·관리자만
alter policy track_checkins_public_read on public.track_checkins
  using (user_id = auth.uid() or is_admin());
-- 2) 후기 비회원 즉시 공개 차단: anon insert는 pending 강제
alter policy reviews_insert_all on public.reviews
  with check (status = 'pending');
-- 3) 장소 수정 제출은 운영자·관리자만 (author_id 본인 강제 포함)
alter policy place_edits_insert_all on public.place_edits
  with check (author_id = auth.uid() and (is_admin() or exists (
    select 1 from public.operator_places op
    where op.user_id = auth.uid() and op.place_id = place_edits.place_id)));
alter policy place_edits_public_insert on public.place_edits
  with check (author_id = auth.uid() and (is_admin() or exists (
    select 1 from public.operator_places op
    where op.user_id = auth.uid() and op.place_id = place_edits.place_id)));
-- 4) payload 크기 제한
alter table public.claims add constraint claims_payload_size
  check (pg_column_size(payload) < 1000000);
alter table public.place_edits add constraint place_edits_payload_size
  check (pg_column_size(payload) < 1000000);
