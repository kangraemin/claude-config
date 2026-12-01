#!/usr/bin/env python3
"""itch.io 게임 페이지 공개 상태 바꾸기(draft/restricted/published) — 헤드리스 Playwright, 사용자 Chrome 건드리지 않음.
사용: itch_set_visibility.py <edit_id> <draft|restricted|published> [--user-env ITCH_USERNAME --pw-env ITCH_PASSWORD]
  - 개인 kangraemin: ITCH_USERNAME/ITCH_PASSWORD (~/.claude/.env). 사업자 oguriworks: --user-env BIZ_ITCH_ID --pw-env BIZ_ITCH_PW (~/.claude/sns.env)
  - Chrome Profile 1의 itch 로그인은 다른 계정(ramang)이라 Chrome으로는 kangraemin 페이지를 못 고친다(2026-11-07 확인).
  - 값은 출력하지 않는다. 마지막 줄 RESULT: OK <상태> / CAPTCHA / FAIL
"""
import os,sys,re,argparse
from playwright.sync_api import sync_playwright
ap=argparse.ArgumentParser(); ap.add_argument('eid'); ap.add_argument('state',choices=['draft','restricted','published'])
ap.add_argument('--user-env',default='ITCH_USERNAME'); ap.add_argument('--pw-env',default='ITCH_PASSWORD'); a=ap.parse_args()
def env(n):
    if os.environ.get(n): return os.environ[n]
    for f in ['~/.claude/.env','~/.claude/sns.env']:
        p=os.path.expanduser(f)
        if os.path.exists(p):
            for l in open(p):
                if l.startswith(n+'='): return l.split('=',1)[1].strip().strip('"').strip("'")
    sys.exit(f'RESULT: FAIL env {n} 없음')
with sync_playwright() as pw:
    b=pw.chromium.launch(); p=b.new_page()
    p.goto('https://itch.io/login'); p.fill('input[name=username]',env(a.user_env)); p.fill('input[name=password]',env(a.pw_env))
    p.click('form .button, button[type=submit]'); p.wait_for_load_state('networkidle')
    if 'recaptcha' in p.content() and '/login' in p.url: print('RESULT: CAPTCHA'); sys.exit(2)
    p.goto(f'https://itch.io/game/edit/{a.eid}'); p.wait_for_load_state('networkidle')
    r=p.query_selector(f'[name="game[published]"][value={a.state}]')
    if not r: print('RESULT: FAIL 편집 화면 없음 '+p.url); sys.exit(1)
    r.click(); p.click('button:has-text("Save")'); p.wait_for_load_state('networkidle')
    p.goto(f'https://itch.io/game/edit/{a.eid}'); p.wait_for_load_state('networkidle')
    cur=p.eval_on_selector('[name="game[published]"]:checked','e=>e.value')
    print(f'RESULT: {"OK" if cur==a.state else "FAIL"} {cur}'); b.close()
