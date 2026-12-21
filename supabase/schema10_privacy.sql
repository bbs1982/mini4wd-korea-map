-- R-전체점검-01 1단계: 아이디->이메일 조회 차단 (2026-12-21 대장 승인 #33)
revoke execute on function public.email_for_login_id(text) from anon, authenticated, public;
