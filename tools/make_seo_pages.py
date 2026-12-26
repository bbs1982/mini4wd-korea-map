#!/usr/bin/env python3
"""카붐맵 검색용 정적 페이지 생성 (한국·일본 시험). data.json에서만 생성."""
import json, html, pathlib, datetime
ROOT=pathlib.Path(__file__).resolve().parent.parent
BASE='https://bbs1982.github.io/mini4wd-korea-map'
def esc(s): return html.escape(str(s or '').replace('무료','').strip())
def page(title,desc,canonical,body):
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}"><link rel="canonical" href="{canonical}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:image" content="{BASE}/og.png">
<style>body{{font-family:sans-serif;max-width:760px;margin:0 auto;padding:20px;line-height:1.6;color:#14213d}}a{{color:#0d2fa8}}h1{{font-size:26px}}.card{{border:1px solid #d9e0f2;border-radius:12px;padding:14px;margin:10px 0}}</style></head>
<body>{body}<hr><p><a href="{BASE}/">카붐맵 Kaboom Map 세계 타미야 미니카 경기장·매장 지도</a></p></body></html>"""
def main():
    d=json.loads((ROOT/'data.json').read_text())
    urls=[BASE+'/',BASE+'/ko/tools/course-maker.html',BASE+'/ko/tools/bracket-maker.html']
    for cc,cname in [('KR','한국'),('JP','일본')]:
        places=[p for p in d['places'] if p.get('cc')==cc]
        good=[p for p in places if (p.get('d') or p.get('m') or p.get('u'))]
        out=ROOT/'ko'/'places'/cc; out.mkdir(parents=True,exist_ok=True)
        items=''
        for p in sorted(places,key=lambda x:(x.get('r',''),x.get('n',''))):
            kind='경기장' if p.get('t')=='c' else '매장'
            if p in good:
                items+=f'<div class="card"><a href="{BASE}/ko/places/{cc}/{p["id"]}.html">{esc(p["n"])}</a> · {esc(p.get("r"))} 타미야 미니카 {kind}<br>{esc(p.get("a"))}</div>'
                body=f'<h1>{esc(p["n"])}</h1><p>{esc(p.get("r"))} 타미야 미니카 {kind}</p><p>주소: {esc(p.get("a"))}</p>'
                if p.get('d'): body+=f'<p>{esc(p["d"])}</p>'
                if p.get('m'): body+=f'<p>{esc(p["m"])}</p>'
                if p.get('u'): body+=f'<p><a href="{esc(p["u"])}" rel="noopener">공식 링크</a></p>'
                body+=f'<p><a href="{BASE}/#place={p["id"]}">카붐맵 지도에서 보기</a> · <a href="{BASE}/ko/places/{cc}.html">{cname} 미니카 경기장·매장 목록</a></p><p>정보는 참고용이며 영업 여부와 대회 일정은 방문 전 확인 바랍니다.</p>'
                title=f'{p["n"]} | {p.get("r","")} 타미야 미니카 {kind} - 카붐맵'
                desc=f'{p["n"]} {p.get("a","")} 타미야 미니카 {kind} 정보와 대회 일정을 카붐맵에서 확인하세요.'
                (out/f'{p["id"]}.html').write_text(page(title,desc,f'{BASE}/ko/places/{cc}/{p["id"]}.html',body))
                urls.append(f'{BASE}/ko/places/{cc}/{p["id"]}.html')
            else:
                items+=f'<div class="card">{esc(p["n"])} · {esc(p.get("r"))} 타미야 미니카 {kind}<br>{esc(p.get("a"))}</div>'
        body=f'<h1>{cname} 타미야 미니카 경기장·매장 {len(places)}곳</h1><p>{cname} 미니카 경기장과 매장 목록입니다. 지역별 경기장 정보와 대회 일정을 확인하세요.</p>{items}'
        (ROOT/'ko'/'places'/f'{cc}.html').write_text(page(f'{cname} 미니카 경기장·매장 목록 - 카붐맵',f'{cname} 타미야 미니카 경기장·매장 {len(places)}곳 목록과 주소, 대회 일정 안내.',f'{BASE}/ko/places/{cc}.html',body))
        urls.append(f'{BASE}/ko/places/{cc}.html')
        print(cc,len(places),'detail',len(good))
    today=datetime.date.today().isoformat()
    sm='<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+'\n'.join(f'<url><loc>{u}</loc><lastmod>{today}</lastmod></url>' for u in urls)+'\n</urlset>\n'
    (ROOT/'sitemap.xml').write_text(sm)
    print('urls',len(urls))
if __name__=='__main__': main()
