#!/usr/bin/env python3
"""지식센터 입문 글 다국어 생성기.

사용법: python3 -I tools/guide_i18n.py
- 원본은 ko/guide/NN-*.html 하나만 쓴다.
- 이 스크립트를 한 번 실행하면 적용 언어 전체 페이지, 언어 선택창,
  hreflang, 사이트맵, 지식센터 목차 링크가 함께 갱신된다.
- 새 글은 ko/guide/ 에 원본을 추가하고 다시 실행하면 된다.
"""
import hashlib, html, json, os, re, sys, time, urllib.parse, urllib.request
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://kaboommap.com'
LANGS = [
    ('ko', '🇰🇷 한국어'), ('en', '🇺🇸 English'), ('ja', '🇯🇵 日本語'),
    ('zh-TW', '🇹🇼 繁體中文'), ('zh-HK', '🇭🇰 繁體中文'), ('zh', '🇨🇳 简体中文'),
    ('th', '🇹🇭 ไทย'), ('id', '🇮🇩 Indonesia'), ('tl', '🇵🇭 Filipino'),
    ('ms', '🇲🇾 Bahasa Melayu'), ('vi', '🇻🇳 Tiếng Việt'), ('it', '🇮🇹 Italiano'),
    ('es', '🇪🇸 Español'), ('fr', '🇨🇦 Français'), ('km', '🇰🇭 ខ្មែរ'),
    ('ar', '🇦🇪 العربية'),
]
GT = {'zh-HK': 'zh-TW'}
CACHE_PATH = os.path.join(ROOT, 'tools', 'guide_i18n_cache.json')
cache = json.load(open(CACHE_PATH, encoding='utf-8')) if os.path.exists(CACHE_PATH) else {}

PROTECT = [('미니사구', 'Mini 4WD'), ('미니카', 'Mini 4WD'), ('타미야', 'Tamiya'),
           ('카붐맵', 'Kaboom Map'), ('입문-', 'Guide-'), ('튜닝-', 'Tuning-')]

def translate_batch(texts, lang):
    """texts(list[str]) -> 번역 list. 캐시 사용, 한 번에 묶어 요청."""
    if lang == 'ko':
        return list(texts)
    out = [None] * len(texts)
    todo = []
    for i, t in enumerate(texts):
        key = lang + ':' + hashlib.sha1(t.encode()).hexdigest()
        if key in cache:
            out[i] = cache[key]
        else:
            todo.append((i, t, key))
    # 3500자 단위로 묶기
    chunks, cur, cur_len = [], [], 0
    for item in todo:
        if cur and cur_len + len(item[1]) > 1200:
            chunks.append(cur); cur, cur_len = [], 0
        cur.append(item); cur_len += len(item[1]) + 12
    if cur:
        chunks.append(cur)
    for chunk in chunks:
        joined = '\n[[[SEP]]]\n'.join(
            __import__('functools').reduce(lambda s, p: s.replace(p[0], p[1]), PROTECT, t)
            for _, t, _ in chunk)
        url = ('https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=ko&tl='
               + GT.get(lang, lang) + '&q=' + urllib.parse.quote(joined))
        for attempt in range(8):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                data = json.loads(urllib.request.urlopen(req, timeout=30).read())
                break
            except Exception:
                if attempt == 7:
                    raise
                time.sleep(15 * (attempt + 1))
        result = data[0] if isinstance(data[0], str) else ''.join(x[0] for x in data[0] if x and x[0])
        parts = re.split(r'\[\[\[SEP\]\]\]', result)
        if len(parts) != len(chunk):
            # 구분자가 깨지면 하나씩 다시
            parts = []
            for _, t, _ in chunk:
                parts.append(translate_batch([t], lang)[0])
        for (i, t, key), p in zip(chunk, parts):
            p = p.strip()
            # 앞뒤 공백은 원문 유지
            lead = t[:len(t) - len(t.lstrip())]
            trail = t[len(t.rstrip()):]
            out[i] = lead + p + trail
            cache[key] = out[i]
        time.sleep(0.2)
        json.dump(cache, open(CACHE_PATH, 'w', encoding='utf-8'), ensure_ascii=False)
    return out

class BodyParser(HTMLParser):
    """body 안쪽을 토큰 목록으로: ('tag', html) / ('text', str)"""
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.tokens, self.in_body, self.skip = [], False, 0
    def handle_starttag(self, tag, attrs):
        if tag == 'body':
            self.in_body = True; return
        if not self.in_body:
            return
        if tag in ('script', 'style'):
            self.skip += 1
        a = ''.join(f' {k}="{html.escape(v, quote=True)}"' if v is not None else f' {k}'
                    for k, v in attrs)
        self.tokens.append(('tag', f'<{tag}{a}>'))
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
    def handle_endtag(self, tag):
        if tag == 'body':
            self.in_body = False; return
        if not self.in_body:
            return
        if tag in ('script', 'style') and self.skip:
            self.skip -= 1
        self.tokens.append(('tag', f'</{tag}>'))
    def handle_data(self, data):
        if self.in_body and not self.skip:
            self.tokens.append(('text', data))
    def handle_entityref(self, name):
        if self.in_body:
            self.tokens.append(('text', f'&{name};'))
    def handle_charref(self, name):
        if self.in_body:
            self.tokens.append(('text', f'&#{name};'))

def article_files():
    d = os.path.join(ROOT, 'ko', 'guide')
    return sorted(f for f in os.listdir(d) if re.match(r'(?:\d+|t\d+)-.*\.html$', f))

def load_article(fname):
    src = open(os.path.join(ROOT, 'ko', 'guide', fname), encoding='utf-8').read()
    p = BodyParser(); p.feed(src)
    tokens = p.tokens
    # 기존 이전글/다음글 문단 제거 (자동으로 다시 붙임)
    joined = ''.join(v for _, v in tokens)
    for _ in range(30):
        u = html.unescape(joined)
        if u == joined: break
        joined = u
    joined = re.sub(r'<nav(?:(?!</nav>).)*</nav>', '', joined, flags=re.S)
    joined = re.sub(r'<p>(?:(?!</p>).)*이전글(?:(?!</p>).)*</p>', '', joined, flags=re.S)
    joined = re.sub(r'<p><a href="https://kaboommap\.com/#team">목록으로 뒤로 가기</a></p>\s*$', '', joined)
    # 이미지 경로는 한국어 폴더 공용으로
    joined = re.sub(r'src="(?!https?:|/)([^"]+\.svg)"', r'src="/ko/guide/\1"', joined)
    # 다시 토큰화
    p2 = BodyParser(); p2.feed('<body>' + joined + '</body>')
    tokens = p2.tokens
    title_m = re.search(r'<h1>(.*?)</h1>', joined, re.S)
    title = re.sub(r'<[^>]+>', '', title_m.group(1)).strip() if title_m else fname
    texts = [v for k, v in tokens if k == 'text' and v.strip()]
    return {'file': fname, 'tokens': tokens, 'title': title, 'texts': texts}

def render_body(art, lang, translated_texts):
    it = iter(translated_texts)
    out = []
    for k, v in art['tokens']:
        if k == 'text' and v.strip():
            out.append(html.escape(next(it), quote=False))
        else:
            out.append(v)
    return ''.join(out)

def hreflangs(fname):
    lines = [f'<link rel="alternate" hreflang="{c}" href="{BASE}/{c}/guide/{fname}">'
             for c, _ in LANGS]
    lines.append(f'<link rel="alternate" hreflang="x-default" href="{BASE}/ko/guide/{fname}">')
    return '\n'.join(lines)

def selector(lang, fname):
    opts = ''.join(
        f'<option value="{BASE}/{c}/guide/{fname}"{" selected" if c == lang else ""}>{name}</option>'
        for c, name in LANGS)
    return ('<nav style="display:flex;justify-content:flex-end;margin-bottom:12px">'
            f'<select aria-label="Language" onchange="location.href=this.value" '
            f'style="min-height:44px;border-radius:99px;padding:6px 12px;font-weight:700">{opts}</select></nav>')

STYLE = ('body{font-family:sans-serif;max-width:760px;margin:0 auto;padding:20px;'
         'line-height:1.7;color:#14213d}img{max-width:100%}a{color:#0d2fa8}')

def page(lang, fname, title, desc, body):
    rtl = ' dir="rtl"' if lang == 'ar' else ''
    ld = json.dumps({'@context': 'https://schema.org', '@type': 'Article',
                     'headline': title, 'inLanguage': lang,
                     'url': f'{BASE}/{lang}/guide/{fname}',
                     'publisher': {'@type': 'Organization', 'name': 'Kaboom Map'}, 'datePublished': '2026-12-31', 'dateModified': '2027-01-01'},
                    ensure_ascii=False)
    return (f'<!DOCTYPE html><html lang="{lang}"{rtl}><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(title)} - Kaboom Map</title>'
            f'<meta name="description" content="{html.escape(desc, quote=True)}">'
            f'<link rel="canonical" href="{BASE}/{lang}/guide/{fname}">\n{hreflangs(fname)}\n'
            f'<meta property="og:title" content="{html.escape(title, quote=True)}">'
            f'<meta property="og:description" content="{html.escape(desc, quote=True)}">'
            f'<meta property="og:type" content="article">'
            f'<meta property="og:url" content="{BASE}/{lang}/guide/{fname}">'
            f'<script type="application/ld+json">{ld}</script>'
            f'<style>{STYLE}</style></head><body>{selector(lang, fname)}<p style="color:#667085;font-size:14px">2026-12-31 · Updated 2027-01-01</p>{body}</body></html>')

def main():
    arts = [load_article(f) for f in article_files()]
    # 언어별 제목 번역 (목차·이전/다음용)
    titles = {}
    for code, _ in LANGS:
        titles[code] = translate_batch([a['title'] for a in arts], code)
    nav_words = {}
    for code, _ in LANGS:
        nav_words[code] = translate_batch(
            ['이전글', '다음글', '목록으로 뒤로 가기', '입문 시리즈 목차'], code)
    for code, _ in LANGS:
        outdir = os.path.join(ROOT, code, 'guide')
        os.makedirs(outdir, exist_ok=True)
        for idx, art in enumerate(arts):
            translated = translate_batch(art['texts'], code)
            body = render_body(art, code, translated)
            same=lambda j: 0<=j<len(arts) and arts[j]['file'].startswith('t')==art['file'].startswith('t')
            prev = (f'<a href="{arts[idx-1]["file"]}">{html.escape(nav_words[code][0])} '
                    f'{html.escape(titles[code][idx-1])}</a>') if same(idx-1) else html.escape(nav_words[code][0])
            nxt = (f'<a href="{arts[idx+1]["file"]}">{html.escape(nav_words[code][1])} '
                   f'{html.escape(titles[code][idx+1])}</a>') if same(idx+1) else html.escape(nav_words[code][1])
            body += (f'<p>{prev} · {nxt}</p>'
                     f'<p><a href="{BASE}/#team">{html.escape(nav_words[code][2])}</a></p>')
            desc_src = next((t.strip() for t in translated if len(t.strip()) > 30), titles[code][idx])
            desc = re.sub(r'\s+', ' ', desc_src)[:155]
            open(os.path.join(outdir, art['file']), 'w', encoding='utf-8').write(
                page(code, art['file'], titles[code][idx], desc, body))
        # 목차 index
        items = ''.join(
            f'<p><a href="{a["file"]}">{html.escape(titles[code][i])}</a></p>'
            for i, a in enumerate(arts))
        idx_body = (f'<h1>{html.escape(nav_words[code][3])}</h1>{items}'
                    f'<p><a href="{BASE}/#team">{html.escape(nav_words[code][2])}</a></p>')
        open(os.path.join(outdir, 'index.html'), 'w', encoding='utf-8').write(
            page(code, '', nav_words[code][3], nav_words[code][3], idx_body)
            .replace(f'{BASE}/{code}/guide/"', f'{BASE}/{code}/guide/"'))
        print(code, 'done')
    json.dump(cache, open(CACHE_PATH, 'w', encoding='utf-8'), ensure_ascii=False)
    update_sitemap(arts)
    update_src(arts, titles)
    print('ALL DONE', len(arts), 'articles x', len(LANGS), 'languages')

def update_sitemap(arts):
    path = os.path.join(ROOT, 'sitemap.xml')
    s = open(path, encoding='utf-8').read()
    s = re.sub(r'<url>(?:(?!</url>).)*/guide/(?:(?!</url>).)*</url>\n?', '', s, flags=re.S)
    if 'xmlns:xhtml' not in s:
        s = s.replace('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                      'xmlns:xhtml="http://www.w3.org/1999/xhtml">')
    import datetime
    today = datetime.date.today().isoformat()
    blocks = []
    for fname in [''] + [a['file'] for a in arts]:
        for code, _ in LANGS:
            alts = ''.join(
                f'<xhtml:link rel="alternate" hreflang="{c}" href="{BASE}/{c}/guide/{fname}"/>'
                for c, _ in LANGS)
            alts += f'<xhtml:link rel="alternate" hreflang="x-default" href="{BASE}/ko/guide/{fname}"/>'
            blocks.append(f'<url><loc>{BASE}/{code}/guide/{fname}</loc>'
                          f'<lastmod>{today}</lastmod>{alts}</url>')
    s = s.replace('</urlset>', '\n'.join(blocks) + '\n</urlset>')
    open(path, 'w', encoding='utf-8').write(s)

def update_src(arts, titles):
    path = os.path.join(ROOT, 'src.html')
    s = open(path, encoding='utf-8').read()
    toc = {code: [[titles[code][i], f'{BASE}/{code}/guide/{a["file"]}']
                  for i, a in enumerate(arts) if not a['file'].startswith('t')] for code, _ in LANGS}
    ttoc = {code: [[titles[code][i], f'{BASE}/{code}/guide/{a["file"]}']
                  for i, a in enumerate(arts) if a['file'].startswith('t')] for code, _ in LANGS}
    block = ('/* GUIDE_TOC_START (tools/guide_i18n.py 자동 생성) */\n'
             'const GUIDE_TOC=' + json.dumps(toc, ensure_ascii=False) + ';\n'
             'const TUNING_TOC=' + json.dumps(ttoc, ensure_ascii=False) + ';\n'
             '/* GUIDE_TOC_END */')
    if 'GUIDE_TOC_START' in s:
        s = re.sub(r'/\* GUIDE_TOC_START.*?GUIDE_TOC_END \*/', block, s, flags=re.S)
    else:
        s = s.replace('let knCat=null;', block + '\nlet knCat=null;')
    s = re.sub(r"const tocs=.*;",
               "const tocs=[[],GUIDE_TOC[st.lang]||GUIDE_TOC.en,TUNING_TOC[st.lang]||TUNING_TOC.en];", s, count=1)
    open(path, 'w', encoding='utf-8').write(s)

if __name__ == '__main__':
    main()
