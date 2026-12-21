-- 보안 수정 1차 (2026-12-21 대장 승인 #36)
alter policy results_admin_write on public.results using (is_admin()) with check (is_admin());
alter policy timeattack_admin_write on public.timeattack using (is_admin()) with check (is_admin());
alter policy claims_insert_all on public.claims with check (user_id is null or user_id = auth.uid());
alter policy claims_public_insert on public.claims with check (user_id is null or user_id = auth.uid());
create or replace function public.withdraw_cleanup() returns void
language plpgsql security definer set search_path = public as $$
begin
  update public.profiles set nickname='탈퇴회원', email=null, login_id=null, country=null,
    avatar_url=null, bio=null, team_id=null, home_track_id=null, team_role=null, role='member'
  where id = auth.uid();
  delete from public.operator_places where user_id = auth.uid();
end $$;
revoke execute on function public.withdraw_cleanup() from anon, public;
grant execute on function public.withdraw_cleanup() to authenticated;
