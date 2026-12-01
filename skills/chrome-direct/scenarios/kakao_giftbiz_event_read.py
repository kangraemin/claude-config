# 사용법: kakao_giftbiz_event_read.py <이벤트URL> <출력폴더>
# 카카오 선물하기 for Biz 이벤트 폼(Profile 1): 로그아웃이면 QR 로그인(알림 봇으로 QR) → 로그인되면 폼 칸 읽기. 제출 안 함.
import sys, time, os, subprocess, urllib.parse, json
sys.path.insert(0, '/Users/ram/.claude/skills/chrome-direct')
import chromectl as c
from PIL import Image
EV = sys.argv[1]  # https://event-giftbiz.kakao.com/apply/<id> (kko.to 짧은 주소면 풀어서)
OUT = sys.argv[2]; TMP = '/tmp/kakao-ev'
QR = 'https://accounts.kakao.com/qr_login/?continue=' + urllib.parse.quote(EV, safe='') + '&lang=ko'
def env():
    d = {}
    for l in open(os.path.expanduser('~/.claude/.env')):
        if '=' in l and not l.startswith('#'):
            k, v = l.strip().split('=', 1); d[k] = v.strip().strip('"\'')
    return d['RAM_NOTI_TG_TOKEN'], d['RAM_NOTI_TG_CHAT_ID']
def send_qr(t):
    tok, chat = env()
    c.goto(t, QR); time.sleep(6)
    import base64
    du = c.js_json(t, "const cv=document.querySelector('canvas'); if(!cv) return ''; const o=document.createElement('canvas'); o.width=360;o.height=360; const x=o.getContext('2d'); x.fillStyle='#fff'; x.fillRect(0,0,360,360); x.drawImage(cv,30,30); return o.toDataURL('image/png')")
    if not du: print('no canvas'); return
    open(f'{TMP}/.qr_crop.png','wb').write(base64.b64decode(du.split(',',1)[1]))
    subprocess.run(['curl','-s','-o','/dev/null','-F',f'chat_id={chat}','-F',f'photo=@{TMP}/.qr_crop.png','-F',
        'caption=카카오 로그인 QR (이벤트 응모 폼 칸 확인용, 제출 안 함) — 카톡 더보기 > 스캔',f'https://api.telegram.org/bot{tok}/sendPhoto'])
    print('QR sent', time.strftime('%H:%M:%S'), flush=True)
def host(t):
    return c.js_json(t, 'return location.hostname')
t = c.new_tab(EV, profile='Profile 1'); time.sleep(7)
txt = c.js_json(t, 'return document.body.innerText')
if '로그인한 후 응모' in txt:
    send_qr(t); last = time.time(); start = time.time()
    while True:
        time.sleep(5)
        try: h = host(t)
        except Exception: h = ''
        if h and 'accounts.kakao.com' not in h: break
        if time.time() - start > 900: print('RESULT: TIMEOUT'); c.close_tab(t); sys.exit(1)
        if time.time() - last > 270: send_qr(t); last = time.time()
    c.goto(t, EV); time.sleep(8)
# 칸 읽기 (QR은 canvas toDataURL로 뽑음 — screencapture는 권한 없어 실패, 11/14)
r = c.js_json(t, '''
const els=[...document.querySelectorAll('input,textarea,select,button,label,h1,h2,h3,strong,p,li')];
return {url:location.href,text:document.body.innerText.slice(0,8000),
 inputs:[...document.querySelectorAll('input,textarea,select')].map(e=>({tag:e.tagName,type:e.type,name:e.name,ph:e.placeholder,accept:e.accept,req:e.required}))}''')
json.dump(r, open(f'{OUT}/.form_read.json','w'), ensure_ascii=False, indent=1)

print('RESULT: OK', r['url'])
