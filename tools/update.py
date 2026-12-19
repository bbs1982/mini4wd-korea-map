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
    return places


def build_html(data):
    src = open(os.path.join(ROOT, 'src.html'), encoding='utf-8').read()
    css = open(os.path.join(ROOT, 'style.css'), encoding='utf-8').read()
    js = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(src.replace('__CSS__', css).replace('__DATA__', js))


def main():
    path = os.path.join(ROOT, 'data.json')
    if '--build' not in sys.argv:
        # 네이버·타미야 사이트가 해외(GitHub 서버)에서 가끔 막혀, 실패하면 마지막으로 받은 목록을 그대로 씀
        cpath = os.path.join(HERE, 'source_cache.json')
        cache = json.load(open(cpath, encoding='utf-8')) if os.path.exists(cpath) else {}
        try:
            folder, bm = fetch_naver()
            cache['naver'] = {'folder': folder, 'bookmarks': bm}
        except Exception as e:
            print('네이버 지도 접속 실패, 마지막 목록 사용:', e)
            folder, bm = cache['naver']['folder'], cache['naver']['bookmarks']
        try:
            official, coords = fetch_tamiya()
            cache['tamiya'] = {'official': official, 'coords': coords}
        except Exception as e:
            print('타미야 사이트 접속 실패, 마지막 목록 사용:', e)
            official, coords = cache['tamiya']['official'], {k: tuple(v) for k, v in cache['tamiya']['coords'].items()}
        json.dump(cache, open(cpath, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        places = build_places(folder, bm, official, coords)
        now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d')
        old = {}
        if os.path.exists(path):
            old = {p['id']: p for p in json.load(open(path, encoding='utf-8'))['places']}
        first = not old
        for p in places:  # 공식 목록에서 처음 본 날 = 새로 추가된 날 (맨 처음 실행 때는 0 = 기준)
            if p['c'] is None:
                was = old.get(p['id'], {})
                p['c'] = was.get('c', 0 if first else int(datetime.datetime.now().timestamp() * 1000))
                p['up'] = was.get('up', p['c'])
        gone = [o['n'] for i, o in old.items() if i not in {p['id'] for p in places}]
        data = {'checked': now, 'folder': {'name': folder['name'].strip(), 'by': (folder.get('placeUserProfile') or {}).get('nick', '')},
                'gone': gone, 'places': places}
        json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        print(f"장소 {len(places)}곳 (네이버 {len(bm)}, 타미야 공식 {len(official)}건 합침), 목록에서 빠진 곳 {len(gone)}")
    data = json.load(open(path, encoding='utf-8'))
    build_html(data)
    print('index.html 만듦')


if __name__ == '__main__':
    main()
