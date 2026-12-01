# 일본 가게 중 크롬 수집에서 번호를 못 받은 곳(멀리 떨어짐 300m+, 못 찾음)을 다시 본다. 사용자 11/7 "155곳은 확인해바".
# 검색어를 세 가지(이름+주소, 이름+지역, 이름만)로 바꿔 가며, 결과 목록이면 위 3곳을 다 본다.
# 받아들이는 기준: (1) 우리 좌표와 300m 안, 또는 (2) 이름이 맞고 구글 주소가 우리 주소(시·구·정·번지 숫자)와 맞음 → 이때는 우리 좌표(무료 지오코딩)가 틀린 것이라 구글 좌표로 바꾼다.
# 둘 다 아니면 place_review에 이유와 후보를 남긴다. 국내 수집과 같은 탭 이름을 쓰니 국내 수집을 멈추고 돌린다. LLM 없음.
import json, glob, os, sys, re, time, random, math, struct, base64, urllib.parse, unicodedata
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct'))
import chromectl as c
D = os.path.expanduser('~/programming/vibecoding/mukmap/rawdata/jp-test/y2')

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
    common = sum(1 for ch in set(a) if ch in b)
    return common / max(1, len(set(a))) >= 0.7
def addr_ok(ours, g):
    o = unicodedata.normalize('NFKC', ours or ''); g = unicodedata.normalize('NFKC', g or '')
    if not o or not g: return False
    city = re.search(r'(?:都|道|府|県)?(.+?(?:市|区|町|村|郡))', re.sub(r'^.+?(?:都|道|府|県)', '', o))
    if city and city.group(1)[-4:] not in g: return False
    nums = re.findall(r'\d+', re.split(r'\s|ビル|B\d|\dF', o)[0])[:3]
    gn = re.findall(r'\d+', re.sub(r'〒?\d{3}-\d{4}', '', g))
    return bool(nums) and all(n in gn for n in nums)

T = os.path.join(os.path.dirname(D), 'transcripts')
def video_text(s):
    t = os.path.join(T, (s.get('videoId') or '') + '.txt')
    return norm((s.get('title') or '') + ' ' + (open(t).read() if os.path.exists(t) else ''))
def city_ok(ours, g):
    o = unicodedata.normalize('NFKC', ours or ''); g = unicodedata.normalize('NFKC', g or '')
    city = re.search(r'(.+?(?:市|区|町|村|郡))', re.sub(r'^.+?(?:都|道|府|県)', '', o))
    return bool(city) and city.group(1)[-4:] in g
def video_ok(s, k):
    # 영상 제목·자막에 구글 후보 이름(지점명 빼고 앞 2글자 이상)이 나오고, 같은 시·구에 있으면 맞는 가게로 본다
    src = video_text(s); g = norm(re.split(r'\s', k['name'] or '')[0])
    return len(g) >= 2 and g in src and city_ok(s.get('address'), k['addr'])

files = {f: json.load(open(f)) for f in sorted(glob.glob(D + '/shops_*.json'))}
todo = [(f, s) for f, S in files.items() for s in S if not s.get('placeId') and s.get('lat') and not s.get('place_review')]
if len(sys.argv) > 1: todo = todo[:int(sys.argv[1])]
print('TODO', len(todo), flush=True)
PAGE = """const h=document.querySelector('h1.DUwDvf');const a=document.querySelector('button[data-item-id=address]');
const f=[...document.querySelectorAll('div[role=feed] a.hfpxzc')].slice(0,3).map(x=>({href:x.href,name:x.getAttribute('aria-label')}));
return {u:location.href,h1:h?h.innerText:'',addr:a?(a.getAttribute('aria-label')||a.innerText).replace(/^[^\\p{L}\\d]+/u,'').replace(/^住所:\\s*/,'').trim():'',feed:f,
bot:/unusual traffic|通常と異なるトラフィック|sorry\\/index/.test(location.href+document.body.innerText.slice(0,2000))}"""
tab = str(c.new_tab('https://www.google.com/maps?hl=ja', profile='Profile 1')); time.sleep(5)

def load(u):
    prev = c.js_json(tab, 'return location.href', timeout=60)
    c.goto(tab, u); r = {}
    for _ in range(10):
        time.sleep(1.5)
        try: r = c.js_json(tab, PAGE, timeout=60)
        except Exception: continue
        if r.get('bot') or (r.get('u') != prev and ('/maps/place/' in r['u'] and r.get('h1') or r.get('feed'))): break
    time.sleep(random.uniform(3, 7))
    return r
def cand(u, name, addr):
    ft = re.search(r'!1s(0x[0-9a-f]+:0x[0-9a-f]+)', u); ll = re.search(r'!3d(-?[\d.]+)!4d(-?[\d.]+)', u)
    if not ft or not ll: return None
    return {'ft': ft.group(1), 'name': name, 'addr': addr, 'lat': float(ll.group(1)), 'lng': float(ll.group(2))}

stat = {'near': 0, 'addr': 0, 'video': 0, 'review': 0}
def save():
    for f, S in files.items(): json.dump(S, open(f, 'w'), ensure_ascii=False, indent=1)
for i, (f, s) in enumerate(todo):
    qs = [' '.join(x for x in [s.get('name'), s.get('address')] if x), ' '.join(x for x in [s.get('name'), s.get('area')] if x), s.get('name', '')]
    seen, best, why = set(), None, ''
    for q in dict.fromkeys(x for x in qs if x):
        r = load('https://www.google.com/maps/search/?api=1&query=' + urllib.parse.quote(q) + '&hl=ja')
        if r.get('bot'): print('BOT_CHECK stop', i, flush=True); save(); raise SystemExit(2)
        cs = []
        if '/maps/place/' in r.get('u', '') and r.get('h1'): cs.append(cand(r['u'], r['h1'], r.get('addr', '')))
        for x in r.get('feed') or []:
            k = cand(x['href'], x['name'], '')
            if k and k['ft'] not in seen and name_ok(s['name'], k['name']):
                # 목록 후보는 주소가 없으니 열어서 읽는다
                p = load(x['href']); k = cand(p.get('u', x['href']), p.get('h1') or x['name'], p.get('addr', '')) or k
            cs.append(k)
        for k in filter(None, cs):
            if k['ft'] in seen: continue
            seen.add(k['ft'])
            d = dist(s['lat'], s['lng'], k['lat'], k['lng']); k['d'] = round(d)
            if d <= 300 and name_ok(s['name'], k['name']): best, why = k, 'near'; break
            if name_ok(s['name'], k['name']) and addr_ok(s.get('address'), k['addr']): best, why = k, 'addr'; break
            if not k['addr'] and (name_ok(s['name'], k['name']) or norm(k['name'])[:2] in video_text(s)):
                p = load('https://www.google.com/maps/place/?q=place_id:' + pid(k['ft'])); k['addr'] = p.get('addr', '')
            if video_ok(s, k): best, why = k, 'video'; break
        if best: break
    if best:
        s.update(placeId=pid(best['ft']), placeName=best['name'], placeAddress=best['addr'], place_src='chrome_recheck', place_check=why)
        s.pop('place_far_chrome', None)
        if why in ('addr', 'video'):
            s.update(geo_old=[s['lat'], s['lng']], lat=best['lat'], lng=best['lng'], geo='chrome_place')
        stat[why] += 1; print('OK', why, best['d'], s['name'], '->', best['name'], '|', best['addr'], flush=True)
    else:
        s['place_review'] = {'seen': len(seen)}
        stat['review'] += 1; print('REVIEW', s['name'], '|', s.get('address'), 'cands', len(seen), flush=True)
    if i % 10 == 9: save(); print('PROGRESS', i + 1, stat, flush=True)
save(); c.close_tab(tab)
print('DONE', len(todo), stat)
