# 3차 확인: 2차(jp_recheck)에서도 place_review로 남은 일본 가게.
# 사용자 11/7 "댓글 확인하고 그래도 안되면 스샷으로 봤음" → 영상 설명란·댓글(yt-dlp)에서 그 가게의 食べログ 링크를 찾고,
# 食べログ 페이지(크롬, curl은 막힘)에서 전화·좌표를 읽어 구글맵을 전화번호로 검색한다. LLM 없음.
# 받는 기준: 구글 가게 전화 = 食べログ 전화, 또는 이름이 비슷하고 食べログ 좌표와 300m 안.
# 설명란·댓글에 링크가 없으면 화면 캡처(youtubeScript worker/frame_review.capture_sheet)로 간판을 사람이(또는 Claude가) 본다.
import json, glob, os, sys, re, time, random, math, struct, base64, urllib.parse, unicodedata, subprocess
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct'))
import chromectl as c
D = os.path.expanduser('~/programming/vibecoding/mukmap/rawdata/jp-test/y2')
CM = os.environ.get('CM_DIR', os.path.join(os.path.dirname(D), 'comments'))
os.makedirs(CM, exist_ok=True)

def pid(ft):
    a, b = (int(x, 16) for x in ft.split(':'))
    return base64.urlsafe_b64encode(b'\x0a\x12\x09' + struct.pack('<Q', a) + b'\x11' + struct.pack('<Q', b)).decode().rstrip('=')
def dist(a, b, c_, d):
    r = math.radians
    return 6371000 * math.hypot((r(d) - r(b)) * math.cos((r(a) + r(c_)) / 2), r(c_) - r(a))
def norm(x): return re.sub(r'[\s・･\-‐ー－()（）「」『』〜~&＆.,、。!！?？\'"]', '', unicodedata.normalize('NFKC', x or '')).lower()
def name_ok(a, b):
    a, b = norm(a), norm(b)
    if not a or not b: return False
    if a in b or b in a: return True
    return sum(1 for ch in set(a) if ch in b) / max(1, len(set(a))) >= 0.7
def digits(x):
    d = re.sub(r'\D', '', unicodedata.normalize('NFKC', x or ''))
    return ('0' + d[2:] if d.startswith('81') else d)[-10:]
def strict_name(a, b):
    a, b = norm(a), norm(b)
    return bool(a and b) and (a in b or b in a)
def pref(x):
    m = re.search(r'(東京都|北海道|(?:京都|大阪)府|.{2,3}県)', unicodedata.normalize('NFKC', x or ''))
    return m.group(1) if m else ''

def video_meta(v):
    p = os.path.join(CM, v + '.info.json')
    if not os.path.exists(p):
        subprocess.run(['yt-dlp', '-q', '--skip-download', '--write-comments', '--write-info-json', '--extractor-args',
                        'youtube:max_comments=60,all,0;comment_sort=top', '-o', os.path.join(CM, v),
                        'https://www.youtube.com/watch?v=' + v], capture_output=True, timeout=300)
    if not os.path.exists(p): return '', []
    j = json.load(open(p))
    return j.get('description') or '', [x.get('text', '') for x in j.get('comments') or []]

TB = re.compile(r'https?://(?:s\.)?tabelog\.com/[a-z]+/A\d+/A\d+/\d+/?')
def tabelog_url(s, desc, comments):
    # 가게 이름 줄 바로 뒤(5줄 안)의 食べログ 링크. 이름 줄 앞에 링크가 오는 채널도 있어 앞 3줄도 본다.
    L = desc.splitlines(); n = norm(s['name'])
    for i, l in enumerate(L):
        if n and (n in norm(l) or (len(norm(l)) >= 3 and norm(l) in n)):
            for k in list(range(i, min(len(L), i + 6))) + list(range(max(0, i - 3), i)):
                m = TB.search(L[k])
                if m: return m.group(0), 'desc'
    urls = TB.findall(desc)
    if len(set(urls)) == 1: return urls[0], 'desc_only'
    for t in comments:
        if n and n in norm(t):
            m = TB.search(t)
            if m: return m.group(0), 'comment'
    return None, ''

TBJS = """const o={};for(const s of document.querySelectorAll('script[type="application/ld+json"]')){try{const j=JSON.parse(s.textContent);
for(const x of [].concat(j)){if(x['@type']==='Restaurant'){o.name=x.name;o.tel=x.telephone;o.lat=x.geo&&x.geo.latitude;o.lng=x.geo&&x.geo.longitude;
o.addr=x.address&&[x.address.addressRegion,x.address.addressLocality,x.address.streetAddress].join('');}}}catch(e){}}
o.busy=/アクセスが集中/.test(document.title);return o;"""
PAGE = """const h=document.querySelector('h1.DUwDvf');const a=document.querySelector('button[data-item-id=address]');
const p=document.querySelector('button[data-item-id^="phone:tel:"]');
const f=[...document.querySelectorAll('div[role=feed] a.hfpxzc')].slice(0,3).map(x=>({href:x.href,name:x.getAttribute('aria-label')}));
return {u:location.href,h1:h?h.innerText:'',addr:a?(a.getAttribute('aria-label')||a.innerText).replace(/^[^\\p{L}\\d]+/u,'').replace(/^住所:\\s*/,'').trim():'',
tel:p?p.getAttribute('data-item-id').replace('phone:tel:',''):'',feed:f,
bot:/unusual traffic|通常と異なるトラフィック|sorry\\/index/.test(location.href+document.body.innerText.slice(0,2000))}"""

def load(tab, u, js, ok):
    c.goto(tab, u); r = {}
    for _ in range(12):
        time.sleep(1.5)
        try: r = c.js_json(tab, js, timeout=60)
        except Exception: continue
        if ok(r): break
    time.sleep(random.uniform(3, 7))
    return r

files = {f: json.load(open(f)) for f in sorted(glob.glob(D + '/shops_*.json'))}
todo = [(f, s) for f, S in files.items() for s in S if not s.get('placeId') and s.get('place_review') and not s.get('place_tabelog_done')]
print('TODO', len(todo), flush=True)
tab = str(c.new_tab('https://www.google.com/maps?hl=ja', profile='Profile 1')); time.sleep(5)
stat = {'tel': 0, 'near': 0, 'moved': 0, 'no_link': 0, 'miss': 0}
try:
    for f, s in todo:
        desc, cms = video_meta(s.get('videoId', ''))
        url, src = tabelog_url(s, desc, cms)
        if not url:
            s['place_review'].update(tabelog='none'); stat['no_link'] += 1; print('NOLINK', s['name'], flush=True); continue
        t = load(tab, url, TBJS, lambda r: r.get('name') or r.get('busy'))
        if t.get('busy'): print('TABELOG_BUSY stop'); break
        s['tabelog'] = url
        qs = [x for x in [(t.get('name') or s['name']) + ' ' + (t.get('addr') or s.get('address') or ''), t.get('tel') if digits(t.get('tel')) else ''] if x and x.strip()]
        best = why = None
        for q in qs:
            r = load(tab, 'https://www.google.com/maps/search/?api=1&query=' + urllib.parse.quote(q) + '&hl=ja', PAGE,
                     lambda r: r.get('bot') or (r.get('h1') and '/maps/place/' in r.get('u', '')) or r.get('feed'))
            if r.get('bot'): print('BOT_CHECK stop'); raise SystemExit(2)
            direct = bool(r.get('h1'))
            cands = [r] if direct else [load(tab, x['href'], PAGE, lambda r: r.get('h1')) for x in (r.get('feed') or [])[:3]]
            for k in cands:
                ft = re.search(r'!1s(0x[0-9a-f]+:0x[0-9a-f]+)', k.get('u', '')); ll = re.search(r'!3d(-?[\d.]+)!4d(-?[\d.]+)', k.get('u', ''))
                if not ft: continue
                d = dist(float(t['lat']), float(t['lng']), float(ll.group(1)), float(ll.group(2))) if ll and t.get('lat') else 1e9
                if t.get('tel') and digits(k.get('tel')) and digits(k['tel']) == digits(t['tel']): best, why = (k, ft, ll), 'tel'
                elif d <= 300 and (name_ok(s['name'], k['h1']) or name_ok(t.get('name'), k['h1'])): best, why = (k, ft, ll), 'near'
                # 이전한 가게: 구글이 이름+옛 주소 검색에서 곧바로 이 가게를 열고, 이름이 같고, 같은 도·현이면 지금 자리로 본다
                elif direct and (strict_name(s['name'], k['h1']) or strict_name(t.get('name'), k['h1'])) and pref(t.get('addr') or s.get('address')) and pref(t.get('addr') or s.get('address')) in (k.get('addr') or ''): best, why = (k, ft, ll), 'moved'
                if best: break
            if best: break
        if best:
            k, ft, ll = best
            s.update(placeId=pid(ft.group(1)), placeName=k['h1'], placeAddress=k.get('addr', ''), place_src='chrome_tabelog', place_check=why)
            if why == 'moved': s['place_moved'] = True
            if ll:
                g = (float(ll.group(1)), float(ll.group(2)))
                if s.get('lat') and dist(s['lat'], s['lng'], *g) > 300: s.update(geo_old=[s['lat'], s['lng']], lat=g[0], lng=g[1], geo='chrome_place')
            s.pop('place_review', None); stat[why] += 1; print('OK', why, s['name'], '->', k['h1'], '|', k.get('addr'), flush=True)
        else:
            s['place_review'].update(tabelog=url, tabelog_tel=t.get('tel')); stat['miss'] += 1; print('MISS', s['name'], t, flush=True)
        s['place_tabelog_done'] = True
finally:
    for f, S in files.items(): json.dump(S, open(f, 'w'), ensure_ascii=False, indent=1)
    try: c.close_tab(tab)
    except Exception: pass
print('DONE', stat)
