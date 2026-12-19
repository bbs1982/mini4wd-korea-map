"""한글 주소·이름을 로마자(영문)로 바꿉니다."""
import re
I=['g','kk','n','d','tt','r','m','b','pp','s','ss','','j','jj','ch','k','t','p','h']
V=['a','ae','ya','yae','eo','e','yeo','ye','o','wa','wae','oe','yo','u','wo','we','wi','yu','eu','ui','i']
F=['','k','k','k','n','n','n','t','l','k','m','l','l','l','p','l','m','p','p','t','t','ng','t','t','k','t','p','t']
LI={1:'g',4:'n',7:'d',8:'r',16:'m',17:'b',19:'s',20:'ss',22:'j',23:'ch',25:'t',26:'p',27:'h'}
def rr(w):
    sy=[];o=''
    for ch in w:
        c=ord(ch)-0xAC00
        if 0<=c<11172: sy.append((c//588,(c%588)//28,c%28))
        else: sy.append(ch)
    for i,s in enumerate(sy):
        if isinstance(s,str): o+=s;continue
        a,b,f=s; ini=I[a]
        if i>0 and not isinstance(sy[i-1],str):
            pf=sy[i-1][2]
            if a==11 and pf in LI: ini=LI[pf] if pf!=8 else 'r'
            if a==5 and pf in(4,8): ini='l'
            if a==5 and pf not in(0,4,8): ini='n'
        o+=ini+V[b]
        nx=sy[i+1] if i+1<len(sy) else None
        if f:
            if nx and not isinstance(nx,str) and nx[0]==11 and f in LI: continue
            ff=F[f]
            if nx and not isinstance(nx,str):
                if nx[0] in(2,6) and ff=='k': ff='ng'
                if nx[0] in(2,6) and ff=='p': ff='m'
                if nx[0] in(2,6) and ff=='t': ff='n'
                if nx[0]==5 and ff=='n': ff='l'
                if nx[0]==5 and ff=='k': ff='ng'
            o+=ff
    return o
PROV={'세종':'Sejong','세종특별자치시':'Sejong','충청남도':'Chungcheongnam-do','충청북도':'Chungcheongbuk-do','경상북도':'Gyeongsangbuk-do','전라남도':'Jeollanam-do','전라북도':'Jeonbuk','전북':'Jeonbuk','전북특별자치도':'Jeonbuk','강원도':'Gangwon-do','강원특별자치도':'Gangwon-do','제주':'Jeju','제주특별자치도':'Jeju','울산':'Ulsan','울산광역시':'Ulsan','대전':'Daejeon','대전광역시':'Daejeon','인천광역시':'Incheon','수원':'Suwon-si','성남':'Seongnam-si','서울':'Seoul','서울특별시':'Seoul','경기':'Gyeonggi-do','경기도':'Gyeonggi-do','인천':'Incheon','인천광역시':'Incheon','부산':'Busan','부산광역시':'Busan','대구':'Daegu','대구광역시':'Daegu','광주':'Gwangju','광주광역시':'Gwangju','경남':'Gyeongsangnam-do','경상남도':'Gyeongsangnam-do','경북':'Gyeongsangbuk-do','충남':'Chungcheongnam-do','충북':'Chungcheongbuk-do','전남':'Jeollanam-do','전남광주':'Jeollanam-do','강원':'Gangwon-do'}
SUF=[('번길','beon-gil'),('대로','daero'),('로','ro'),('길','gil'),('시','si'),('구','gu'),('군','gun'),('읍','eup'),('면','myeon'),('동','dong')]
def part(t):
    m=re.match(r'^(.+?)(로|길)(\d+)번길$',t)
    if m: return rr(m.group(1)).capitalize()+'-'+('ro' if m.group(2)=='로' else 'gil')+' '+m.group(3)+'beon-gil'
    m=re.match(r'^(.+?)(대로|로|길)(\d+)길$',t)
    if m: return rr(m.group(1)).capitalize()+'-'+{'대로':'daero','로':'ro','길':'gil'}[m.group(2)]+' '+m.group(3)+'-gil'
    m=re.match(r'^(.+?)(\d+)길$',t)
    if m: return rr(m.group(1)).capitalize()+m.group(2)+'-gil'
    for k,v in SUF:
        if t.endswith(k) and len(t)>len(k): 
            st=t[:-len(k)]
            if k=='대로': return rr(st).capitalize()+'-daero'
            return rr(st).capitalize()+'-'+v
    return None
def addr(a):
    a=re.sub(r'\(.*?\)','',a).replace(',',' ');tk=a.split()
    if not tk: return ''
    prov=PROV.get(tk[0]); rest=tk[1:] if prov else tk
    adm=[];road=None;num=None;extra=[]
    for t in rest:
        if num is None and re.match(r'^\d+(-\d+)?$',t): num=t;continue
        if num is None:
            p=part(t)
            if p and (p.endswith('-ro') or '-ro ' in p or '-gil ' in p or '-daero ' in p or p.endswith('-gil') or p.endswith('daero') or 'beon-gil' in p): road=p
            elif p: adm.append(p)
            continue
        m=re.match(r'^(\d+)층$',t)
        if m: extra.append(m.group(1)+'F')
        m=re.match(r'^(\d+)호$',t)
        if m: extra.append('#'+m.group(1))
    s=' '.join(x for x in [num,road] if x)
    out=', '.join([x for x in [' '.join(extra)] if x]+[s]+adm[::-1]+([prov] if prov else []))
    return out+', Korea'
# 영어 단어를 한글로 적은 말은 발음이 아니라 영어 그대로 (외국인이 읽기 쉽게)
LOAN = [('브이티엑스', 'VTX'), ('플라모델', 'Plamodel'), ('미니카', 'Mini 4WD'), ('타미야', 'Tamiya'), ('아카데미', 'Academy'), ('인터내셔널', 'International'),
        ('팩토리', 'Factory'), ('하비', 'Hobby'), ('알씨', 'RC'), ('토이', 'Toy'), ('몰', 'Mall'), ('월드', 'World'),
        ('사이언스', 'Science'), ('과학', 'Science'), ('스카이', 'Sky'), ('브라더', 'Brother'), ('마트', 'Mart'), ('코리아', 'Korea'),
        ('티엑스', 'TX'), ('브이', 'V'), ('이디', 'ED'), ('엠제이', 'MJ'), ('캠핑장', 'Camping'), ('캠핑', 'Camping'), ('경기장', 'Track'),
        ('랜드', 'Land'), ('포커스', 'Focus'), ('비스타', 'Vista'), ('네이버', 'Naver'), ('롯데', 'Lotte'), ('모형', 'Model'),
        ('점', 'Branch')]


def _word(w):
    # 단어 안에서 영어식 낱말을 먼저 바꾸고 나머지만 발음으로 적음
    out, i = [], 0
    while i < len(w):
        for k, v in LOAN:
            if w.startswith(k, i):
                out.append(v)
                i += len(k)
                break
        else:
            j = i
            while j < len(w) and not any(w.startswith(k, j) for k, _ in LOAN):
                j += 1
            out.append(rr(w[i:j]).capitalize())
            i = j
    return ' '.join(out)


def name(n):
    s = re.sub(r'[가-힣]+', lambda m: ' ' + _word(m.group(0)) + ' ', n)
    s = re.sub(r'\s*([()])\s*', lambda m: (' (' if m.group(1) == '(' else ') '), s)
    return re.sub(r'\s+', ' ', s).replace('( ', '(').replace(' )', ')').strip()
