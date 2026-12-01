#!/usr/bin/env python3
"""[로그인] 티스토리(카카오 계정) 로그인 확인 → 로그아웃이면 카카오 QR을 텔레그램으로 보내고 로그인될 때까지 기다린다.

  tistory_login.py [--blog ramconomy]   # exit 0 RESULT: OK, 2 RESULT: TIMEOUT
- 카카오 비밀번호는 쓰지 않는다(QR 전용). 사람은 카톡 더보기 > 스캔만 한다.
- QR은 canvas라 화면 캡처·자르기 대신 canvas.toDataURL()로 바로 뽑는다(2026-11-10).
- QR은 약 4분 40초 유효 → 270초마다 페이지를 다시 열어 새 QR을 보낸다(최대 --minutes분).
- 로그인 판정은 '<blog>.tistory.com/manage'를 열었을 때 hostname이 그 블로그인지로 본다(로그인 화면은 www.tistory.com/accounts.kakao.com).
"""
import argparse, base64, os, subprocess, sys, time
sys.path.insert(0, os.path.expanduser('~/.config/claude-accounts/personal/skills/chrome-direct'))
import chromectl as c

ap = argparse.ArgumentParser()
ap.add_argument('--blog', default='ramconomy')
ap.add_argument('--profile', default='Profile 1')
ap.add_argument('--minutes', type=int, default=25)
a = ap.parse_args()
TMP = '/tmp/tistory-login'; os.makedirs(TMP, exist_ok=True)
MANAGE = f'https://{a.blog}.tistory.com/manage'


def tg_env():
    e = {}
    for l in open(os.path.expanduser('~/.claude/.env')):
        l = l.strip().removeprefix('export ')
        if '=' in l and not l.startswith('#'):
            k, v = l.split('=', 1); e[k] = v.strip('"\'')
    return e['RAM_NOTI_TG_TOKEN'], e['RAM_NOTI_TG_CHAT_ID']


def host(t):
    return c.run_js(t, 'location.hostname') or ''


def send_qr(t):
    c.goto(t, 'https://www.tistory.com/auth/login'); time.sleep(5)
    c.run_js(t, "setTimeout(()=>{const e=[...document.querySelectorAll('a,button')].find(e=>/카카오계정으로 로그인/.test(e.innerText));e&&e.click()},10);'ok'"); time.sleep(6)
    if host(t).endswith('tistory.com') and host(t) != 'www.tistory.com':
        return False  # 카카오 세션이 살아 있어 바로 들어감
    c.run_js(t, "setTimeout(()=>{const e=[...document.querySelectorAll('a,button')].find(e=>/QR코드 로그인/.test(e.innerText));e&&e.click()},10);'ok'"); time.sleep(6)
    data = c.run_js(t, "(()=>{const cv=document.querySelector('canvas');return cv?cv.toDataURL('image/png'):''})()") or ''
    if not data.startswith('data:image'):
        c.shot(t, f'{TMP}/qr_full.png'); path = f'{TMP}/qr_full.png'
    else:
        from PIL import Image
        open(f'{TMP}/qr_raw.png', 'wb').write(base64.b64decode(data.split(',', 1)[1]))
        im = Image.open(f'{TMP}/qr_raw.png').convert('RGB')
        pad = Image.new('RGB', (im.width + 80, im.height + 80), 'white'); pad.paste(im, (40, 40))
        pad.resize((pad.width * 3, pad.height * 3), Image.NEAREST).save(f'{TMP}/qr.png'); path = f'{TMP}/qr.png'
    tok, chat = tg_env()
    subprocess.run(['curl', '-s', '-o', '/dev/null', '-F', f'chat_id={chat}', '-F', f'photo=@{path}', '-F',
                    'caption=티스토리(카카오) 로그인 QR — 카톡 더보기 > 스캔', f'https://api.telegram.org/bot{tok}/sendPhoto'])
    print(f'QR sent {time.strftime("%H:%M:%S")} {path}', flush=True)
    return True


t = c.new_tab(MANAGE, profile=a.profile); time.sleep(7)
try:
    if host(t) == f'{a.blog}.tistory.com':
        print('RESULT: OK already'); sys.exit(0)
    if send_qr(t):
        last, end = time.time(), time.time() + a.minutes * 60
        while time.time() < end:
            h = host(t)
            if h.endswith('tistory.com') and h != 'www.tistory.com':
                break
            if time.time() - last > 270:
                send_qr(t); last = time.time()
            time.sleep(3)
        else:
            print('RESULT: TIMEOUT'); sys.exit(2)
    time.sleep(4); c.goto(t, MANAGE); time.sleep(6)
    print('RESULT:', 'OK' if host(t) == f'{a.blog}.tistory.com' else f'FAIL {c.run_js(t, "location.href")}')
finally:
    c.close_tab(t)
