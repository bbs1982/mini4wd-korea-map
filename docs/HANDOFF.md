# 인수인계: 전국 타미야 미니카 경기장/매장 (AI 협업 체계)

## 0. 사용자와 목표
- 사용자: 비개발자, 한국어(음성 받아쓰기 많음). 호칭 "대장님" 정도로 친근하게.
- 목표: 전국 미니4WD 경기장·매장·대회를 한곳에 모아 한국인·외국인이 찾게 함. 수익보다 "미니카 붐 부활".
- 슬로건: "어릴 적 그 설레던 마음으로, 다시 한번 전국에 미니카 붐을!"
- 사이트명: 전국 타미야 미니카 경기장/매장
- 분류 규칙: 트랙 + 대회/주행 = 경기장, 쇼핑몰 있음/한국타미야 등록 = 매장, 둘 다면 둘 다 표시. 다람쥐과학=경기장만, 꼬마자동차=경기장+매장.
- 고정 제약: 추가 비용 0원 / 기존 데이터·회원정보·게시글·자동업데이트 훼손 금지 / 사용자 개인정보(이메일 등) 외부 전송 금지 / 통화 인증번호 반복 금지.
- 사장님 문자 발송: 사이트 완성 전까지 **보류**(사용자가 하지 말라고 함). 초안은 docs/MUSE-TASKS.md.

## 1. 역할 분담 (AI 3명)
| 역할 | 담당 |
|---|---|
| 클로드(나) | 프런트(src.html/style.css), 데이터 수집(tools/update.py), 자동 업데이트(GitHub Actions), 점검·리뷰, 영문명 |
| 뮤즈 | Supabase 백엔드(로그인·게시판·팀·결과·타임어택·문의), 13개국어, PWA, 개인정보처리방침 |
| GPT | 조사·문구·프롬프트 초안 (사용자가 클로드·뮤즈에 전달) |

**협업 규칙(중요)**
1. 뮤즈가 작업 중일 때 클로드는 사이트 파일을 수정하지 않는다(조사·점검만). 사용자가 "뮤즈 끝났다"고 하면 클로드가 한 번에 수정.
2. 파일을 통째로 덮어쓰지 않는다. 항상 최신 src.html을 먼저 읽고 필요한 부분만 수정. (뮤즈가 오래된 복사본으로 두 번 덮어써서 클로드 수정이 사라진 적 있음.)
3. index.html은 직접 수정 금지(매일 자동 재생성). src.html / style.css / data.json 수정 후 `python3 -I tools/update.py --build`.
4. 일본 사이트 조사 같은 작업은 "조사만" 요청이면 코드·DB·배포 금지.

## 2. 구조
- 저장소: github.com/bbs1982/mini4wd-korea-map (로컬 /home/user/mini4wd-korea-map)
- 사이트: https://bbs1982.github.io/mini4wd-korea-map/ (GitHub Pages)
- src.html(`__CSS__`,`__DATA__` 템플릿) + style.css + data.json → index.html
- 매일 03:17 KST GitHub Actions(.github/workflows/update.yml)가 update.py 실행 → data.json, index.html, tools/source_cache.json 커밋. 소스 실패 시 캐시 폴백(재시도 4회).
- 데이터원: 네이버 지도 북마크, 한국타미야 매장/대회 게시판, 타미야 구글캘린더(이 환경에서 차단→캐시, 2024-09 이후 갱신 없음). 수동 보정은 tools/manual.json(roles, mall, n, d, ne, venues 별칭).
- 백엔드: Supabase(주소는 backend-config.js, anon 키는 공개용). SQL은 supabase/schema.sql ~ schema8-teams.sql.
- 푸시: `git -c push.negotiate=true push`(negotiation failed 메시지는 무시), gh는 REST(`gh api`)만.
- 이 환경 허용 호스트: naver.me, map.naver.com, pages.map.naver.com, tamiya.co.kr, whereispost.com, bbs1982.github.io, qhsehbdvfeynuywgddxp.supabase.co (calendar.google.com 불허). 키워드마스터(whereispost.com)는 로봇 확인이 있어 자동 조회 불가 → 사용자가 직접 결과를 캡처해 전달.

## 3. 현재 상태 (2026-12-21 기준)
정상: 사이트 200, 장소 100곳, 13개국어 깨짐 없음, 보호 표(claims/reports/audit_log) 방문자 차단.

**미해결 — DB가 SQL 파일과 다름 (최우선)**
- results/timeattack: `status` 등 컬럼 없음 → 400 (옛날 모양 표, 비어 있음).
- teams/team_members: 방문자 읽기 권한(GRANT) 없음 → 401.
- profiles: region, phone, agree_terms, agree_privacy, withdrawn_at 컬럼 없음(schema4 미실행 추정) → 가입 시 프로필 저장 실패 가능.
- 사용자가 SQL을 실행했다고 했으나 재점검 결과 **변경 없음**. 원인 후보: 다른 Supabase 프로젝트에서 실행 / 중간 에러 / 일부만 붙여넣음. 사용자에게 아래 진단 SQL 결과(또는 빨간 에러)를 요청한 상태.
```sql
select table_name, column_name from information_schema.columns
where table_schema='public' and table_name in ('results','timeattack','teams','team_members')
order by 1, ordinal_position;
```
- 해결 순서: (1) results/timeattack 행 0개 확인 → drop → (2) schema4 → schema7 → schema8 실행 → (3) `grant select on public.teams, public.team_members to anon, authenticated; grant insert, update, delete on public.teams, public.team_members to authenticated;` → (4) 컬럼 확인 쿼리. 이후 클로드가 방문자 기준 REST로 200 여부 재점검. 프로젝트 주소는 `qhsehbdvfeynuywgddxp`로 시작하는지 확인.

**뮤즈 진행 중(A~E)**: trip 라벨(여행·모임) 수정, 13개국어 남은 한글 번역, 개인정보처리방침 보강(보관기간·해외서버·14세 미만), 대회 신청링크 입력칸, 정보 빈 곳 "사장님이세요?" 안내.

## 4. 뮤즈 작업 완료 후 클로드가 할 일 (한 번에)
- 되돌려진 수정 재적용: 트랙 모양 썸네일 `art()`(타미야 주니어 서킷: 긴 타원, 좌 빨강/우 파랑 끝, 흰 직선), `.item h3,.item small{overflow-wrap:anywhere}`, 중복 `🇸🇬 English` 옵션 제거, SVG 음수 height 방지.
- `trip`/`news` 둘 다 "팀 소식"인 라벨 중복 확인.
- tools/cafe_events.py(네이버 카붐카페 → cafe-events.json)를 워크플로에 연결(뮤즈는 워크플로 파일 업로드 권한 없음, 클로드는 있음). GitHub 러너에서 카페 접근 되는지 workflow_dispatch로 시험.
- update.py: 장소 수가 20% 넘게 줄면 게시 중단 + 실패 알림.
- 장소별 정적 페이지 + sitemap(현재 URL 1개) = SEO 효과 가장 큼. JSON-LD, svg aria-label 빈 값 정리.
- 모바일 상단 소개문 접어서 지도가 먼저 보이게.
- posts 목록 조회에서 photo_data 제외(대역폭), 장기적으로 Supabase Storage.
- 불필요 파일 정리: tools/images_b64.py, 오래된 docs/PLATFORM-PLAN.md·SERVER.md.

## 5. 사용자가 할 일
- 위 Supabase SQL 실행 및 결과 공유.
- 네이버 서치어드바이저·구글 서치콘솔에서 소유확인 클릭 + 사이트맵 제출: https://bbs1982.github.io/mini4wd-korea-map/sitemap.xml (메타태그는 이미 index.html에 있음).
- 키워드마스터에서 미니카, 미니카 경기장, 미니카 트랙, 미니카 대회, 타미야 미니카, 미니사구, 미니4WD, 미니카 매장, 미니카붐 검색량 캡처 → 제목 최적화.
- 뮤즈의 일본 사이트 조사 전체 보고서가 오면 클로드가 URL·"확인 못 함" 항목·무료 한도 기준으로 검토.
- 사이트 완성 후 사장님 문자 발송(초안 docs/MUSE-TASKS.md).

## 6. 새 채팅에서 먼저 할 일
1. 이 문서와 docs/MUSE-TASKS.md를 읽는다.
2. `git pull` 후 최신 커밋 확인(뮤즈가 직접 커밋함).
3. 사용자에게 "뮤즈 작업 끝났는지 / SQL 결과"를 물어보고, 끝나기 전엔 읽기 전용 점검만 한다.
4. 점검 방법: Playwright(설치돼 있음)로 라이브 사이트, REST로 방문자 권한 확인(200/401/400 코드로 판별).

- 코스 메이커 탭 추가(2026-12-22, course.html 추가)
