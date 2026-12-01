# 크롬 구글맵 검색으로 일본 가게 구글 가게 ID를 받는다(사용자 11/6 지시, 500곳).
# 주소창의 가게 고유값(0xA:0xB)을 공식 place ID로 바꾼다. 기존 좌표와 300m 넘게 떨어지면 넣지 않고 API 쪽에 남긴다.
# API 작업(places_fill.py)은 좌표 없는 가게부터 앞에서 가져가므로, 이건 뒤에서부터 가져간다. 도는 동안 .chrome.lock을 두어 API 작업이 파일을 같이 쓰지 않게 한다.
# 사람처럼 천천히: 검색 주소를 한 탭에서 차례로 연다(검색창에 JS로 넣으면 결과가 안 바뀌어 안 씀). 4~10초 쉬고, 25~40건마다 1~3분 쉰다. 로봇 확인이 뜨면 멈춘다. LLM 없음.
import json, glob, os, sys, re, time, random, math, struct, base64, urllib.parse
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct'))
import chromectl as c
D = os.path.expanduser('~/programming/vibecoding/mukmap/rawdata/jp-test/y2')
N = int(sys.argv[1]) if len(sys.argv) > 1 else 500

def pid(ft):
    a, b = (int(x, 16) for x in ft.split(':'))
    return base64.urlsafe_b64encode(b'\x0a\x12\x09' + struct.pack('<Q', a) + b'\x11' + struct.pack('<Q', b)).decode().rstrip('=')

def dist(a, b, c_, d):
    r = math.radians
    return 6371000 * math.hypot((r(d) - r(b)) * math.cos((r(a) + r(c_)) / 2), r(c_) - r(a))

files = {f: json.load(open(f)) for f in sorted(glob.glob(D + '/shops_*.json'))}
todo = [(f, s) for f, S in files.items() for s in S if not s.get('placeId') and not s.get('place_none') and not s.get('place_far_chrome') and s.get('lat')]
todo = todo[::-1][:N]
JS = """const h=document.querySelector('h1.DUwDvf');const a=document.querySelector('button[data-item-id=address]');
const f=document.querySelector('div[role=feed] a.hfpxzc');
return {u:location.href,h1:h?h.innerText:'',addr:a?a.innerText.replace(/^\\W+/,'').trim():'',first:f?f.href:'',firstName:f?f.getAttribute('aria-label'):'',
bot:/unusual traffic|通常と異なるトラフィック|sorry\\/index/.test(location.href+document.body.innerText.slice(0,2000))}"""
M = 'google.com/maps'
def url(s):
    q = ' '.join(x for x in [s.get('name', ''), s.get('address') or s.get('area', '')] if x)
    return 'https://www.google.com/maps/search/?api=1&query=' + urllib.parse.quote(q) + '&hl=ja'
LOCK = os.path.join(os.path.dirname(D), '.chrome.lock'); open(LOCK, 'w').write(str(os.getpid()))
import atexit; atexit.register(lambda: os.path.exists(LOCK) and os.remove(LOCK))
def q(s): return ' '.join(x for x in [s.get('name', ''), s.get('address') or s.get('area', '')] if x)
SEARCH = """const i=document.querySelector('#searchboxinput, input[name=q]');if(!i)return {ok:false};
i.focus();const set=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;set.call(i,'');i.dispatchEvent(new Event('input',{bubbles:true}));
set.call(i,%s);i.dispatchEvent(new Event('input',{bubbles:true}));
const b=document.querySelector('#searchbox-searchbutton, button[aria-label=検索], button[aria-label=Search]');
if(b)b.click();else i.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',code:'Enter',keyCode:13,bubbles:true}));return {ok:true}"""
c.new_tab('https://www.google.com/maps?hl=ja', profile='Profile 1'); time.sleep(5)
nextbreak = random.randint(25, 40)
ok = far = miss = 0
def save():
    for f, S in files.items():
        json.dump(S, open(f, 'w'), ensure_ascii=False, indent=1)
for i, (f, s) in enumerate(todo):
    # Chrome이 잠깐 멈추면(응답 12초 넘김) 30초 쉬고 다시. 5번 연속이면 저장하고 멈춘다
    for t in range(5):
        try:
            prev = c.js_json(M, 'return location.href', timeout=60)
            c.goto(M, url(s))
            break
        except Exception as e:
            print('STALL', t + 1, str(e)[:80], flush=True); time.sleep(30)
    else:
        print('STALL_STOP', flush=True); break
    r = {}
    for _ in range(10):
        time.sleep(1.5)
        try:
            r = c.js_json(M, JS, timeout=60)
        except Exception as e:
            r = {}; continue
        if r.get('bot') or (r.get('u') != prev and ('/maps/place/' in r.get('u', '') or r.get('first'))):
            break
    if r.get('bot'):
        print('BOT_CHECK stop at', i, flush=True); break
    u, name = r.get('u', ''), r.get('h1', '')
    if '/maps/place/' not in u and r.get('first'):
        u, name = r['first'], r.get('firstName', '')
    ft = re.search(r'!1s(0x[0-9a-f]+:0x[0-9a-f]+)', u)
    ll = re.search(r'!3d(-?[\d.]+)!4d(-?[\d.]+)', u)
    if not ft or not ll:
        miss += 1; print('MISS', s['name'], flush=True)
    else:
        d = dist(s['lat'], s['lng'], float(ll.group(1)), float(ll.group(2)))
        if d > 300:
            far += 1; s['place_far_chrome'] = round(d); print('FAR', round(d), s['name'], '->', name, flush=True)
        else:
            s.update(placeId=pid(ft.group(1)), placeName=name, placeAddress=r.get('addr', ''), place_src='chrome')
            ok += 1
    if i % 20 == 19:
        save(); print('PROGRESS', i + 1, 'OK', ok, 'FAR', far, 'MISS', miss, flush=True)
    time.sleep(random.uniform(4, 10))
    if i + 1 >= nextbreak:
        b = random.uniform(60, 180); print('BREAK', round(b), flush=True); time.sleep(b); nextbreak = i + 1 + random.randint(25, 40)
save()
c.close_tab(M)
print('DONE', len(todo), 'OK', ok, 'FAR', far, 'MISS', miss)
