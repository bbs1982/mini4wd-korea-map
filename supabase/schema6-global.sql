-- 6단계 글로벌 확장: 회원 국가 코드 저장
-- 사용법: Supabase 대시보드 > SQL Editor에 이 파일 전체를 붙여넣고 Run.
-- 기존 데이터는 삭제하지 않습니다. 여러 번 실행해도 안전합니다.
-- 국가(country)와 사이트 표시 언어는 별도로 관리합니다. 언어 선택은 브라우저에 저장됩니다.

-- 프로필에 국가 코드(ISO 3166-1 alpha-2, 기타는 'XX') 추가. 기존 회원은 null로 남습니다.
alter table public.profiles add column if not exists country text;

-- 국가 코드 형식 검증 (대문자 2자). 이미 있으면 건너뜁니다.
do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conname = 'profiles_country_check'
      and conrelid = 'public.profiles'::regclass
  ) then
    alter table public.profiles
      add constraint profiles_country_check
      check (country is null or country ~ '^[A-Z]{2}$');
  end if;
end $$;

-- 국가별 회원 조회(향후 국가별 필터·통계)용 인덱스
create index if not exists profiles_country_idx on public.profiles(country);

comment on column public.profiles.country is
  '회원 국가 코드 ISO 3166-1 alpha-2 (예: KR, JP, TW, US), 기타는 XX. 표시 언어와 별도 관리.';

select 'ok' as result;
