# 전국 타미야 미니카 경기장/매장 (Tamiya Mini 4WD Korea Tracks & Shops)

전국 미니카 트랙과 대회, 여기서 한 번에.

경기장 · 매장 · 캠핑장 트랙 위치와 전국 경기 달력, 후기, 팀 게시판을 한곳에 모은 모바일 웹 앱입니다. 한국어와 영어를 지원합니다. 이름·주소·지역 검색, 이번 주말 경기 모아보기, 장소별 링크 공유(`#place=<id>`), 홈 화면 설치(PWA)를 지원합니다. 관리자 탭은 주소 뒤에 `?admin=1`을 붙였을 때만 보입니다.

## 파일

| 파일 | 하는 일 |
|---|---|
| `index.html` | 앱 화면 (자동으로 만들어지는 파일, 직접 고치지 마세요) |
| `src.html`, `style.css` | 앱 화면의 원본 |
| `data.json` | 장소 데이터 |
| `tools/update.py` | 네이버 지도 목록과 한국타미야 공식 사이트를 다시 받아와 `data.json`, `index.html`을 새로 만듭니다 |
| `tools/manual.json` | 영어 이름, 종류, 정기 경기 같은 수동 보정 |
| `.github/workflows/update.yml` | 매일 새벽 자동 업데이트 |
| `backend-config.js` | 서버(Supabase) 연결 설정. 비어 있으면 로컬 모드 |
| `supabase/schema.sql` | 서버 표와 접근 규칙 |
| `SERVER.md` | 서버 연결 단계별 안내 |
| `manifest.webmanifest`, `sw.js`, `og.png`, `icon-*.png` | 앱 설치와 공유 미리보기 |

## 직접 실행

```
python3 -I tools/update.py          # 받아오기 + 화면 만들기
python3 -I tools/update.py --build  # 화면만 다시 만들기
```
