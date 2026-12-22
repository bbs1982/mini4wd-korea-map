#!/usr/bin/env python3
# 네이버 카붐카페(미니카붐) 경기장소식·대회공고 글에서 대회 일정을 가져와 cafe-events.json 갱신.
# 무료·비로그인 공개 경로만 시도한다. 가져오지 못하면 전날 파일을 그대로 두고,
# 지난 일정만 정리한다. 어떤 경우에도 종료 코드 0 (워크플로 전체를 깨지 않음).
import json, re, sys, urllib.request, datetime, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'cafe-events.json'
CLUB = '14154176'  # 미니카붐 카페
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
KEYWORDS = ('대회', '레이스', '경기', '예선', '결승', '클래스', '챌린지', '정기전', '오픈전')


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': 'https://m.cafe.naver.com/mn4wd'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode('utf-8', 'replace')


def articles():
    """공개 API/페이지에서 최근 글 (제목, 링크) 목록을 최대한 가져온다."""
    urls = [
        f'https://apis.naver.com/cafe-web/cafe-articleapi/v2.1/cafes/{CLUB}/articles?perPage=50&page=1&menuId=0&viewType=L',
        f'https://apis.naver.com/cafe-web/cafe2/ArticleList.json?search.clubid={CLUB}&search.menuid=0&search.page=1&search.perPage=50&search.boardtype=L',
        f'https://m.cafe.naver.com/ca-fe/web/cafes/{CLUB}/menus/0/articles?page=1',
    ]
    for url in urls:
        try:
            body = fetch(url)
        except Exception as e:
            print('cafe fetch fail:', url.split('?')[0], e)
            continue
        found = []
        # JSON 형태: subject/title + articleId
        for m in re.finditer(r'"(?:subject|title)"\s*:\s*"([^"]{2,120})"[^}]{0,400}?"articleId"\s*:\s*(\d+)', body):
            found.append((m.group(1), m.group(2)))
        for m in re.finditer(r'"articleId"\s*:\s*(\d+)[^}]{0,400}?"(?:subject|title)"\s*:\s*"([^"]{2,120})"', body):
            found.append((m.group(2), m.group(1)))
        if found:
            print(f'cafe articles: {len(found)} from {url.split("?")[0]}')
            return found
        print('cafe no articles parsed:', url.split('?')[0])
    return []


def parse_date(title, today):
    # 제목에서 날짜 추출: 12/25, 12.25, 12월 25일, 2026-12-25 등. 없으면 None (지어내지 않음)
    m = re.search(r'(20\d{2})[-./](\d{1,2})[-./](\d{1,2})', title)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.search(r'(\d{1,2})\s*월\s*(\d{1,2})\s*일', title) or re.search(r'(?<!\d)(\d{1,2})[/.](\d{1,2})(?!\d)', title)
        if not m:
            return None
        mo, d = map(int, m.groups())
        y = today.year + (1 if (mo, d) < (today.month, today.day) and today.month >= 11 else 0)
    try:
        dt = datetime.date(y, mo, d)
    except ValueError:
        return None
    return dt if today - datetime.timedelta(days=1) <= dt <= today + datetime.timedelta(days=60) else None


def main():
    today = datetime.date.today()
    try:
        old = json.loads(OUT.read_text(encoding='utf-8'))
    except Exception:
        old = {'events': []}
    events = [e for e in old.get('events', []) if e.get('date', '') >= today.isoformat()]
    seen = {(e.get('date'), e.get('title')) for e in events}
    added = 0
    try:
        place_names = [p['n'] for p in json.loads((ROOT / 'data.json').read_text(encoding='utf-8'))['places']]
    except Exception:
        place_names = []
    for title, aid in articles():
        title = re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), title)  # \uXXXX 해제
        title = re.sub(r'\s+', ' ', title).strip()
        if not any(k in title for k in KEYWORDS):
            continue
        dt = parse_date(title, today)
        if not dt or (dt.isoformat(), title) in seen:
            continue
        tm = re.search(r'(\d{1,2}):(\d{2})', title)
        events.append({
            'date': dt.isoformat(),
            'place': next((n for n in place_names if n and n in title), ''),
            'time': f'{int(tm.group(1)):02d}:{tm.group(2)}' if tm else '',
            'title': title[:80],
            'url': f'https://m.cafe.naver.com/ca-fe/web/cafes/{CLUB}/articles/{aid}',
        })
        seen.add((dt.isoformat(), title))
        added += 1
    events.sort(key=lambda e: (e['date'], e.get('time', ''), e['title']))
    new = {'events': events, 'updated': today.isoformat()}
    if new != old:
        OUT.write_text(json.dumps(new, ensure_ascii=False, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(f'cafe-events: {len(events)} events, {added} new')


if __name__ == '__main__':
    if '--collect' not in sys.argv:
        print('자동 수집이 꺼져 있어 외부 수집 없이 종료합니다.')
        sys.exit(0)
    try:
        main()
    except Exception as e:
        print('cafe-events skipped:', e)
    sys.exit(0)
