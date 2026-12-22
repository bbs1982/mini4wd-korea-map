"""미니카 전국 지도 데이터 업데이트.

네이버 지도 공유 목록 "타미야 미동여지도"와 한국타미야 공식 사이트(매장 및 경기장 안내)를
다시 받아와 하나로 합치고, index.html을 새로 만듭니다.

    python3 -I tools/update.py          # 받아오기 + 합치기 + index.html 만들기
    python3 -I tools/update.py --build  # 받아오지 않고 data.json으로 index.html만 다시 만들기

필요한 접속 허용 주소: pages.map.naver.com, tamiya.co.kr
"""
import datetime, difflib, time, html, json, os, re, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import romanize  # noqa: E402

NAVER_SHARE = 'bd4338e25b394bfca939922d96e0ab2c'  # https://naver.me/5ow4uYXV
UA = {'User-Agent': 'Mozilla/5.0 (minicar-map updater)'}


def get(url, data=None, referer=None):
    h = dict(UA)
    if referer:
        h['Referer'] = referer
    if data is not None:
        data = urllib.parse.urlencode(data).encode()
        h['Content-Type'] = 'application/x-www-form-urlencoded'
        h['X-Requested-With'] = 'XMLHttpRequest'
    req = urllib.request.Request(url, data=data, headers=h)
    for i in range(4):  # 접속이 가끔 끊겨서 몇 번 다시 시도
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception:
            if i == 3:
                raise
            time.sleep(5 * (i + 1))


def text(s):
    s = re.sub(r'<br\s*/?>', '\n', s)
    s = html.unescape(re.sub(r'<[^>]+>', '', s)).replace('\xa0', ' ')
    return [l.strip() for l in s.split('\n') if l.strip()]


# ---------- 수동 보정: 영어 이름, 종류, 영업시간, 정기 경기 (네이버 메모 기준) ----------
MANUAL = json.load(open(os.path.join(HERE, 'manual.json'), encoding='utf-8'))


def fetch_naver():
    url = f'https://pages.map.naver.com/save-pages/api/maps-bookmark/v3/shares/{NAVER_SHARE}/bookmarks?start=0&limit=5000&sort=lastUseTime'
    d = json.loads(get(url, referer='https://map.naver.com/'))
    return d['folder'], d['bookmarkList']


def fetch_tamiya():
    ref = 'https://tamiya.co.kr/sub/find_store.php'
    page = get(ref)
    out = []
    # 플라모델 팩토리 · 대리점 (영업시간 포함)
    for m in re.finditer(r'<div class="txt_box">\s*<h1>(.*?)</h1>\s*<p>(.*?)</p>', page, re.S):
        name = html.unescape(m.group(1)).strip()
        lines = text(m.group(2))
        tel = next((l[2:].strip() for l in lines if l.startswith('t.')), '')
        ti = next((i for i, l in enumerate(lines) if l.startswith('t.')), len(lines))
        addr = lines[0] if lines else ''
        hours = [l for l in lines[ti + 1:]]
        kind = 'factory' if '플라모델 팩토리' in name else 'dealer'
        out.append({'kind': kind, 'n': name, 'a': addr, 'tel': tel, 'ht': '\n'.join(hours)})
    coords = {}
    for b, kind in (('1', 'store'), ('2', 'circuit')):
        frag = get('https://tamiya.co.kr/sub/find_store_map_ajax.php', {'user_addr': '', 'board_id': b}, ref)
        parts = frag.split('||')
        for m in re.finditer(r'<h1>(.*?)</h1><p>(.*?)</p>(?:<span[^>]*>(.*?)</span>)?', parts[0], re.S):
            lines = text(m.group(2))
            out.append({'kind': kind, 'n': html.unescape(m.group(1)).strip(), 'a': lines[0] if lines else '',
                        'tel': next((l[2:].strip() for l in lines if l.startswith('t.')), ''), 'ht': ''})
        ids = parts[2].strip() if len(parts) > 2 else ''
        mp = get('https://tamiya.co.kr/sub/find_store_map_many.php?' + urllib.parse.urlencode({'board_id': b, 'user_addr': ids}), referer=ref)
        for m in re.finditer(r"content:\s*'<div>(.*?)</div>',\s*latlng:\s*new kakao\.maps\.LatLng\('([\d.]+)','([\d.]+)'\)", mp, re.S):
            coords[html.unescape(m.group(1)).strip()] = (float(m.group(2)), float(m.group(3)))
    return out, coords


# ---------- 한국타미야 공식 대회 일정 ----------
TAMIYA_CALS = [  # https://tamiya.co.kr/sub/tamiya_calendar.php 에 걸린 공개 구글 캘린더
    'c_ea74f182212380a6c678edc134dd04025208a03942a9f11d2c09f2176d0c2f99@group.calendar.google.com',
    'c_09efcca6121ea478687c7f92393b78590ee455c8758479482972185ceb52b393@group.calendar.google.com',
    'c_dc56423e226c6abf283731135fcdf19b249fecef40f50fb3c056a9f6cf0d6483@group.calendar.google.com',
]


def fetch_club_races():
    """'매장 및 경기장 대회 일정' 게시판 표 (분류, 지점, 일시, 종목)."""
    out, seen = [], set()
    for page in range(1, 6):
        s = get(f'https://tamiya.co.kr/bbs/board.php?bo_table=club_race&ser=0&page={page}')
        rows = re.findall(r'<tr>\s*(<td.*?)</tr>', s, re.S)
        new = 0
        for r in rows:
            m = re.findall(r'<td class="(\w+)"><a href="([^"]+)">(.*?)</a></td>', r, re.S)
            if len(m) < 4:
                continue
            cat, venue, date, ev = [html.unescape(re.sub(r'<[^>]+>', '', x[2])).strip() for x in m[:4]]
            dm = re.match(r'(\d{4})\.(\d{1,2})\.(\d{1,2})', date)
            if not dm:
                continue
            u = html.unescape(m[0][1])
            u = u if u.startswith('http') else 'https://tamiya.co.kr' + u
            if u in seen:
                continue
            seen.add(u)
            new += 1
            tm = re.match(r'(\d{1,2}:\d{2})\s*(.*)', ev)
            out.append({'d': '%s-%02d-%02d' % (dm.group(1), int(dm.group(2)), int(dm.group(3))),
                        'tm': tm.group(1) if tm else '', 'ti': cat + (' · ' + (tm.group(2) if tm else ev) if ev else ''),
                        'v': venue, 'u': u})
        if not new:
            break
    return out


def parse_ics(s):
    s = re.sub(r'\r?\n[ \t]', '', s)  # 접힌 줄 펴기
    out = []
    for blk in re.findall(r'BEGIN:VEVENT(.*?)END:VEVENT', s, re.S):
        f = {}
        for line in blk.strip().splitlines():
            k, _, v = line.partition(':')
            f.setdefault(k.split(';')[0], (k, v))
        if 'DTSTART' not in f:
            continue
        k, v = f['DTSTART']
        un = lambda x: x.replace('\\n', ' ').replace('\\,', ',').replace('\\;', ';').replace('\\\\', '\\').strip()
        if len(v) == 8:
            d, tm = '%s-%s-%s' % (v[:4], v[4:6], v[6:8]), ''
        else:
            t = datetime.datetime.strptime(v[:15], '%Y%m%dT%H%M%S')
            if v.endswith('Z'):
                t = t + datetime.timedelta(hours=9)
            d, tm = t.strftime('%Y-%m-%d'), t.strftime('%H:%M')
        out.append({'d': d, 'tm': tm, 'ti': un(f.get('SUMMARY', ('', ''))[1]), 'v': un(f.get('LOCATION', ('', ''))[1]),
                    'u': 'https://tamiya.co.kr/sub/tamiya_calendar.php'})
    return out


def fetch_cal_races():
    out = []
    for c in TAMIYA_CALS:
        out += parse_ics(get('https://calendar.google.com/calendar/ical/%s/public/basic.ics' % urllib.parse.quote(c)))
    return out


def vnorm(s):
    return re.sub(r'\s|타미야|플라모델|팩토리|경기장|미니카|서킷|본점|점$|\(.*?\)', '', s or '').lower()


def attach_races(races, places):
    """대회 장소 이름을 지도 장소와 맞춤. 못 맞추면 p는 빈 값(장소 이름만 표시)."""
    alias = MANUAL.get('venues', {})
    keys = []
    for p in places:
        for n in [p['n']] + [o['n'] for o in p.get('off', [])]:
            k = vnorm(n)
            if len(k) >= 2:
                keys.append((k, p['id']))
    now = datetime.date.today()
    out = []
    for r in races:
        try:
            dd = datetime.date.fromisoformat(r['d'])
        except ValueError:
            continue
        if not (now - datetime.timedelta(days=60) <= dd <= now + datetime.timedelta(days=400)):
            continue
        v = r.get('v', '')
        pid = alias.get(v, '')
        if not pid and v:
            k = vnorm(v)
            pid = next((i for kk, i in keys if kk == k), '') or next((i for kk, i in keys if k and (kk in k or k in kk)), '')
        out.append(dict(r, p=pid))
    out.sort(key=lambda r: (r['d'], r['tm']))
    return out


CIRCUIT_RE = r'경기장|서킷|트랙|레이스|대회|클래스|챌린지|컵|아지트|레이싱|오픈'
SHOP_RE = r'몰\b|몰$|mall|판매|구매|구입|살수있|부품'


def assign_roles(places, races):
    """경기장: 트랙이 있고 경기·대회를 하는 곳 (타미야 공인 경기장, 공식 대회 장소, 정기 경기, 메모·이름의 트랙/대회 내용).
    매장: 한국타미야 매장(팩토리·대리점·취급점)으로 등록됐거나, 쇼핑몰이 있거나 물건을 파는 곳.
    둘 다 맞으면 둘 다 표시. 캠핑장·키즈카페는 원래 종류를 그대로 두고 표시만 더함."""
    rv = {r['p'] for r in races if r.get('p')}
    for p in places:
        man = MANUAL['places'].get(p['n'], {})
        ks = {o['k'] for o in p.get('off', [])}
        tx = ' '.join([p['n'], p.get('d', ''), p.get('m', '')])
        roles = []
        if 'circuit' in ks or p['id'] in rv or p.get('wk') or re.search(CIRCUIT_RE, tx, re.I):
            roles.append('c')
        if ks & {'factory', 'dealer', 'store'} or man.get('mall') or re.search(SHOP_RE, tx, re.I):
            roles.append('s')
        if 'roles' in man:
            roles = list(man['roles'])
        if p['t'] in ('k', 'f'):
            p['ts'] = [p['t']] + roles
        else:
            p['ts'] = roles or [p['t']]
            p['t'] = p['ts'][0]


def akey(a):
    """주소 비교용 열쇠: 도로명(또는 동) + 번지."""
    a = re.sub(r'\(.*?\)', ' ', a).replace(',', ' ')
    m = re.search(r'(\S+(?:로|길))\s*(\d+(?:-\d+)?)', a) or re.search(r'(\S+동)\s*(\d+(?:-\d+)?)', a)
    return (m.group(1) + m.group(2)) if m else re.sub(r'\s', '', a)[:14]


def dist_m(a, b):
    import math
    r = math.pi / 180
    x = math.sin((b[0] - a[0]) * r / 2) ** 2 + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin((b[1] - a[1]) * r / 2) ** 2
    return 12742000 * math.asin(math.sqrt(x))


REG = [('서울', '서울'), ('경기', '경기'), ('인천', '인천'), ('부산', '부산'), ('대구', '대구'), ('광주 ', '광주'), ('광주광역시', '광주'),
       ('대전', '대전'), ('울산', '울산'), ('세종', '세종'), ('경상남도', '경남'), ('경남', '경남'), ('경상북도', '경북'), ('경북', '경북'),
       ('충청남도', '충남'), ('충남', '충남'), ('충청북도', '충북'), ('충북', '충북'), ('전라남도', '전남'), ('전남', '전남'),
       ('전라북도', '전북'), ('전북', '전북'), ('강원', '강원'), ('제주', '제주'), ('수원', '경기'), ('성남', '경기')]


def region(a):
    return next((v for k, v in REG if a.startswith(k)), a.split()[0] if a else '')


def country_of(p):
    """주소와 좌표가 둘 다 한국일 때만 'KR'. 확인할 수 없으면 None."""
    a = (p.get('a') or '').strip()
    lat, lng = p.get('lat'), p.get('lng')
    if (any(a.startswith(k) for k, _ in REG) and isinstance(lat, (int, float)) and isinstance(lng, (int, float))
            and 33.0 <= lat <= 38.7 and 124.5 <= lng <= 132.0):
        return 'KR'
    return None


def build_places(folder, bookmarks, official, coords):
    places = []
    for b in bookmarks:
        dn = (b.get('displayName') or '').strip()
        memo = (b.get('memo') or '').strip()
        name = b['name']
        if b.get('mcidName') == '주소/위치' and dn:
            name = re.split(r'\s+(?=\S*층|센트럴|용산빌딩)', dn)[0]
        man = MANUAL['places'].get(b['name'], {})
        m = b.get('mcidName')
        tx = name + dn + memo
        t = man.get('t') or ('k' if m == '숙박' else 'f' if m in ('여가', '여행') else
                             'c' if re.search('경기장|공인|아지트|서킷|대회|레이싱|경기|트랙|스테이션챌린지', tx) else 's')
        p = {'id': 'b%d' % b['bookmarkId'], 'n': name, 'd': dn if dn != name else '', 't': t, 'r': region(b.get('address') or ''),
             'a': b.get('address') or '', 'lat': round(b['py'], 6), 'lng': round(b['px'], 6), 'm': memo, 'sid': b.get('sid'),
             'u': b.get('url') or '', 'c': b['creationTime'], 'up': b['lastUpdateTime'],
             'nv': ((b.get('bookmarkMismatchInfo') or {}).get('details') or ['?'])[0], 'src': ['naver']}
        if man.get('ne'):
            p['ne'] = man['ne']
        if man.get('n'):  # 이름·한줄 소개 직접 고친 것
            p['n'] = man['n']
        if 'd' in man:
            p['d'] = man['d']
        if man.get('h'):
            p['h'] = man['h']
        if man.get('wk'):
            p['wk'] = man['wk']
        places.append(p)

    # 공식 목록 합치기: 좌표 120m 안 또는 같은 주소면 같은 곳
    ck = {akey(a): ll for a, ll in coords.items()}
    for o in official:
        ll = coords.get(o['a']) or ck.get(akey(o['a']))
        if not ll:
            best = difflib.get_close_matches(re.sub(r'\s', '', o['a']), [re.sub(r'\s', '', a) for a in coords], n=1, cutoff=0.6)
            if best:
                ll = next(v for a, v in coords.items() if re.sub(r'\s', '', a) == best[0])
        ll = ll or tuple(MANUAL.get('coords', {}).get(o['n'], ())) or None
        match = None
        for p in places:
            if akey(p['a']) == akey(o['a']) or (ll and dist_m((p['lat'], p['lng']), ll) < 120):
                match = p
                break
        off = {'k': o['kind'], 'n': o['n'], 'tel': o['tel']}
        if o['ht']:
            off['ht'] = o['ht']
        if match:
            match.setdefault('off', []).append(off)
            if 'tamiya' not in match['src']:
                match['src'].append('tamiya')
            if o['kind'] == 'circuit':
                match['t'] = 'c'
            continue
        if not ll:
            print('좌표를 찾지 못해 건너뜀:', o['n'], o['a'], file=sys.stderr)
            continue
        man = MANUAL['places'].get(o['n'], {})
        p = {'id': 't' + re.sub(r'[^0-9a-z]', '', akey(o['a']).encode('utf-8').hex())[:16], 'n': o['n'], 'd': '',
             't': man.get('t') or ('c' if o['kind'] == 'circuit' else 's'), 'r': region(o['a']), 'a': o['a'],
             'lat': round(ll[0], 6), 'lng': round(ll[1], 6), 'm': '', 'sid': None, 'u': '', 'c': None, 'up': None,
             'nv': '', 'src': ['tamiya'], 'off': [off]}
        if man.get('ne'):
            p['ne'] = man['ne']
        places.append(p)

    for p in places:
        if p.get('off'):  # 같은 매장이 여러 목록에 나오면 하나로
            seen = {}
            for o in p['off']:
                k = re.sub(r'\s|타미야|경기장|\(.*?\)', '', o['n']) + o['k'][0]
                if k in seen:
                    seen[k].update({x: v for x, v in o.items() if v})
                else:
                    seen[k] = dict(o)
            p['off'] = list(seen.values())
        p['ae'] = romanize.addr(p['a'])
        p.setdefault('ne', romanize.name(p['n']))
        tx = p['n'] + ' ' + p['d'] + ' ' + p['m']
        g = []
        ks = {o['k'] for o in p.get('off', [])}
        if 'circuit' in ks or re.search('공인|스테이션챌린지', tx): g.append('off')
        if ks & {'factory', 'dealer', 'store'}: g.append('ts')
        if re.search('5레인', tx): g.append('5l')
        if re.search('실내트랙|방갈로안 트랙|실내', tx): g.append('in')
        if re.search('주차', tx): g.append('pk')
        if p['t'] == 's' or re.search('부품|판매|살수있', tx) or ks & {'factory', 'dealer', 'store'}: g.append('pt')
        if p['t'] == 'f' or re.search('어린이|키즈', tx): g.append('kd')
        if p.get('wk'): g.append('wk')
        p['g'] = g
        cc = country_of(p)
        if cc:
            p['cc'] = cc
    seen = {}
    for p in places:  # 주소 앞부분이 같은 공식 매장은 id가 겹쳐서 뒤엣것에 번호를 붙임
        seen[p['id']] = seen.get(p['id'], 0) + 1
        if seen[p['id']] > 1:
            p['id'] = '%s-%d' % (p['id'], seen[p['id']])
    return places


def build_html(data):
    src = open(os.path.join(ROOT, 'src.html'), encoding='utf-8').read()
    css = open(os.path.join(ROOT, 'style.css'), encoding='utf-8').read()
    js = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    assert '__CSS__' in src and '__DATA__' in src, 'src.html 플레이스홀더 없음 — 빌드 중단'
    out = src.replace('__CSS__', css).replace('__DATA__', js)
    assert '__CSS__' not in out and '__DATA__' not in out, '플레이스홀더 치환 실패 — 빌드 중단'
    open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(out)


def main():
    path = os.path.join(ROOT, 'data.json')
    if '--build' not in sys.argv:
        print('자동 수집이 꺼져 있어 외부 수집 없이 종료합니다. 빌드는 --build를 사용하세요.')
        return
    if False:
        # 네이버·타미야 사이트가 해외(GitHub 서버)에서 가끔 막혀, 실패하면 마지막으로 받은 목록을 그대로 씀
        cpath = os.path.join(HERE, 'source_cache.json')
        cache = json.load(open(cpath, encoding='utf-8')) if os.path.exists(cpath) else {}

        def guard(name, new_n, old_n):  # 급감 가드: 파싱 이상으로 0건·급감이면 채택하지 않음
            if old_n >= 10 and new_n < old_n * 0.8:
                raise ValueError(f'{name} 급감 {old_n} -> {new_n}건 (80% 미만), 마지막 목록 사용')

        try:
            folder, bm = fetch_naver()
            guard('네이버', len(bm), len(cache.get('naver', {}).get('bookmarks', [])))
            cache['naver'] = {'folder': folder, 'bookmarks': bm}
        except Exception as e:
            print('네이버 지도 접속 실패, 마지막 목록 사용:', e)
            folder, bm = cache['naver']['folder'], cache['naver']['bookmarks']
        try:
            official, coords = fetch_tamiya()
            guard('타미야', len(official), len(cache.get('tamiya', {}).get('official', [])))
            cache['tamiya'] = {'official': official, 'coords': coords}
        except Exception as e:
            print('타미야 사이트 접속 실패, 마지막 목록 사용:', e)
            official, coords = cache['tamiya']['official'], {k: tuple(v) for k, v in cache['tamiya']['coords'].items()}
        for key, fn in (('club_races', fetch_club_races), ('cal_races', fetch_cal_races)):
            try:
                cache[key] = fn()
            except Exception as e:
                print(f'대회 일정({key}) 접속 실패, 마지막 목록 사용:', e)
        places = build_places(folder, bm, official, coords)
        now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d')
        old = {}
        if os.path.exists(path):
            old = {p['id']: p for p in json.load(open(path, encoding='utf-8'))['places']}
        if len(old) >= 10 and len(places) < len(old) * 0.8:  # 급감 가드: 캐시·데이터 오염 방지
            print(f'장소 급감 {len(old)} -> {len(places)}곳 (80% 미만) — 업데이트 중단, 기존 데이터 유지')
            sys.exit(1)
        json.dump(cache, open(cpath, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        first = not old
        for p in places:  # 공식 목록에서 처음 본 날 = 새로 추가된 날 (맨 처음 실행 때는 0 = 기준)
            if p['c'] is None:
                was = old.get(p['id'], {})
                p['c'] = was.get('c', 0 if first else int(datetime.datetime.now().timestamp() * 1000))
                p['up'] = was.get('up', p['c'])
        gone = [o['n'] for i, o in old.items() if i not in {p['id'] for p in places}]
        data = {'checked': now, 'folder': {'name': folder['name'].strip(), 'by': (folder.get('placeUserProfile') or {}).get('nick', '')},
                'gone': gone, 'places': places,
                'races': attach_races(cache.get('club_races', []) + cache.get('cal_races', []), places)}
        assign_roles(places, data['races'])
        json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        print(f"공식 대회 {len(data['races'])}개")
        print(f"장소 {len(places)}곳 (네이버 {len(bm)}, 타미야 공식 {len(official)}건 합침), 목록에서 빠진 곳 {len(gone)}")
    data = json.load(open(path, encoding='utf-8'))
    build_html(data)
    print('index.html 만듦')


if __name__ == '__main__':
    main()
