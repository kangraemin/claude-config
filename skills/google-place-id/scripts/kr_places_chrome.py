# 국내 가게(먹맵 DB, 보이는 것) 구글 가게 ID를 크롬 구글맵 검색으로 받는다. LLM 없음. 사용자 11/6 지시(일본이 잘되면 국내도).
# 결과는 places.json {restaurant_id: {placeId, placeName, placeAddress, d}} 에 쌓고, 다시 돌리면 이어서 한다. DB에는 아직 넣지 않는다.
# 사람처럼 천천히: 한 탭에서 검색 주소를 차례로 열고 4~10초, 25~40건마다 1~3분 쉰다. 로봇 확인이 뜨면 멈춘다. 기존 좌표와 300m 넘게 다르면 far로만 적는다.
import json, os, sys, re, time, random, math, struct, base64, urllib.parse, urllib.request
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct'))
import chromectl as c
H = os.path.dirname(os.path.abspath(__file__)); OUT = H + '/places.json'
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10000
env = dict(l.strip().split('=', 1) for l in open(os.path.expanduser('~/programming/vibecoding/mukmap/.env.local')) if '=' in l and not l.startswith('#'))
U, K = env['NEXT_PUBLIC_SUPABASE_URL'].strip('"\''), env['SUPABASE_SERVICE_ROLE_KEY'].strip('"\'')

def pid(ft):
    a, b = (int(x, 16) for x in ft.split(':'))
    return base64.urlsafe_b64encode(b'\x0a\x12\x09' + struct.pack('<Q', a) + b'\x11' + struct.pack('<Q', b)).decode().rstrip('=')
A = '23456789CFGHJMPQRVWX'
def olc(code):
    # 국내 구글맵 주소엔 좌표(!3d!4d)가 없고 plus code(!20s8Q98HXFQ+XX)만 있다 → 칸 가운데 좌표로 푼다
    code = code.upper().replace('+', '')
    if len(code) < 10 or any(ch not in A for ch in code): return None
    la = lo = 0.0; res = 20.0
    for i in range(0, 10, 2):
        la += A.index(code[i]) * res; lo += A.index(code[i + 1]) * res; res /= 20
    rl, rg = res * 20, res * 20
    for ch in code[10:]:
        rl /= 5; rg /= 4; k = A.index(ch); la += (k // 4) * rl; lo += (k % 4) * rg
    return la - 90 + rl / 2, lo - 180 + rg / 2
def dist(a, b, c_, d):
    r = math.radians
    return 6371000 * math.hypot((r(d) - r(b)) * math.cos((r(a) + r(c_)) / 2), r(c_) - r(a))

rows, last = [], ''
while True:
    q = f'{U}/rest/v1/restaurants?select=id,name,address,lat,lng&is_visible=eq.true&order=id&limit=500' + (f'&id=gt.{last}' if last else '')
    page = json.load(urllib.request.urlopen(urllib.request.Request(q, headers={'apikey': K, 'Authorization': 'Bearer ' + K})))
    rows += page
    if len(page) < 500: break
    last = page[-1]['id']
done = json.load(open(OUT)) if os.path.exists(OUT) else {}
todo = [r for r in rows if str(r['id']) not in done and r.get('lat')][:N]
print('ROWS', len(rows), 'DONE', len(done), 'TODO', len(todo), flush=True)
if not todo: raise SystemExit
JS = """const h=document.querySelector('h1.DUwDvf');const a=document.querySelector('button[data-item-id=address]');
const f=document.querySelector('div[role=feed] a.hfpxzc');
return {u:location.href,h1:h?h.innerText:'',addr:a?a.innerText.replace(/^[^\\p{L}\\d]+/u,'').trim():'',first:f?f.href:'',firstName:f?f.getAttribute('aria-label'):'',
bot:/unusual traffic|비정상적인 트래픽|sorry\\/index/.test(location.href+document.body.innerText.slice(0,2000)),nores:/검색결과가 없습니다|찾을 수 없습니다/.test(document.body.innerText.slice(0,3000))}"""
def url(r): return 'https://www.google.com/maps/search/?api=1&query=' + urllib.parse.quote(f"{r['name']} {r.get('address') or ''}".strip()) + '&hl=ko'
M = 'id:' + str(c.new_tab('https://www.google.com/maps?hl=ko', profile='Profile 1')).removeprefix('id:'); time.sleep(5)  # 자기 탭만 잡는다(다른 지도 탭과 안 섞이게)
ok = far = miss = 0; nextbreak = random.randint(25, 40)
def save(): json.dump(done, open(OUT, 'w'), ensure_ascii=False)
for i, r0 in enumerate(todo):
    # Chrome이 잠깐 멈추면(응답 12초 넘김) 30초 쉬고 다시. 5번 연속이면 저장하고 멈춘다
    for t in range(5):
        try:
            prev = c.js_json(M, 'return location.href', timeout=60)
            c.goto(M, url(r0))
            break
        except Exception as e:
            print('STALL', t + 1, str(e)[:80], flush=True); time.sleep(30)
            if 'no tab matches' in str(e): M = 'id:' + str(c.new_tab('https://www.google.com/maps?hl=ko', profile='Profile 1')).removeprefix('id:'); time.sleep(5)  # 다른 세션 탭 정리로 닫히면 다시 연다
    else:
        print('STALL_STOP', flush=True); break
    r = {}
    for _ in range(10):
        time.sleep(1.5)
        try: r = c.js_json(M, JS, timeout=60) or {}
        except Exception: r = {}; continue
        if r.get('bot') or r.get('nores') or (r.get('u') != prev and ('/maps/place/' in r.get('u', '') or r.get('first'))): break
    if r.get('bot'): print('BOT_CHECK stop at', i, flush=True); break
    u, name = r.get('u', ''), r.get('h1', '')
    if '/maps/place/' not in u and r.get('first'): u, name = r['first'], r.get('firstName', '')
    ft = re.search(r'!1s(0x[0-9a-f]+:0x[0-9a-f]+)', u); ll = re.search(r'!3d(-?[\d.]+)!4d(-?[\d.]+)', u)
    pc = re.search(r'!20s([0-9A-Za-z]+(?:%2B|\+)[0-9A-Za-z]*)', u)
    xy = (float(ll.group(1)), float(ll.group(2))) if ll else (olc(urllib.parse.unquote(pc.group(1))) if pc else None)
    if not ft or not xy:
        miss += 1; done[r0['id']] = {'none': True}
    else:
        d = round(dist(r0['lat'], r0['lng'], xy[0], xy[1]))
        rec = {'placeId': pid(ft.group(1)), 'placeName': name, 'placeAddress': r.get('addr', ''), 'd': d}
        if d > 300: rec['far'] = True; far += 1
        else: ok += 1
        done[r0['id']] = rec
    if i % 20 == 19: save(); print('PROGRESS', i + 1, 'OK', ok, 'FAR', far, 'MISS', miss, flush=True)
    time.sleep(random.uniform(4, 10))
    if i + 1 >= nextbreak:
        time.sleep(random.uniform(60, 180)); nextbreak = i + 1 + random.randint(25, 40)
save(); c.close_tab(M)
print('DONE', len(todo), 'OK', ok, 'FAR', far, 'MISS', miss)
