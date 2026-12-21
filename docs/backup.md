# 백업 절차 (무료 범위)

Supabase 무료 플랜은 자동 백업이 없으므로 수동으로 내보낸다. 추가 비용 0원 원칙 유지.

## 주기
- 월 1회 정기, 큰 변경(SQL 실행·대량 수정) 직전 추가 실행.

## 절차 (대장 또는 승인받은 담당자)
1. Supabase 대시보드 → 프로젝트 `qhsehbdvfeynuywgddxp` → Table Editor.
2. 주요 테이블(profiles, claims, reviews, posts, post_comments, teams, team_members, operator_places, place_edits, reports, tips, results, timeattack, track_checkins, audit_log)을 각각 열어 Export → CSV 다운로드.
3. Auth 사용자 목록: Authentication → Users에서 내보내기(가능한 범위).
4. 파일명에 날짜를 붙여(`backup-YYYYMMDD-<테이블>.csv`) 개인 보관 위치(공개 저장소 금지)에 저장. 개인정보 포함이므로 GitHub 공개 저장소에 올리지 않는다.
5. 장소 데이터(data.json, cafe-events.json)는 GitHub 저장소 이력이 백업 역할을 한다.

## 복구
- CSV를 Table Editor의 Import로 되돌리거나 SQL Editor에서 insert. 복구 전 현재 상태도 먼저 내보낸다.
- 복구는 DB 변경이므로 대장 별도 승인 후 실행한다.
