"""GA4 맞춤 측정기준 보관처리 — GA 화면을 Chrome 'Profile 1'로 조작(서비스 계정은 뷰어라 API 불가).
  python3 ga_archive_dim.py <속성ID> <매개변수> <event|user>
행 메뉴 → 보관 → 확인 창 '보관처리'. 되돌릴 수 없다. 마지막 줄 RESULT: OK|NOT_FOUND|FAIL
검증 2026-11-07: 559872243 잘못 만든 (event, USER) 보관 성공."""
import os, sys, time
sys.path.insert(0, os.path.expanduser('~/.config/claude-accounts/personal/skills/chrome-direct'))
sys.path.insert(0, os.path.dirname(__file__))
import chromectl as c
from _sa import sess, GA_ACCOUNT
prop, param, scope = sys.argv[1], sys.argv[2], sys.argv[3]
SC = 'EVENT' if scope == 'event' else 'USER'
LABEL = '이벤트' if scope == 'event' else '사용자'
s = sess('https://www.googleapis.com/auth/analytics.readonly')
def has():
    r = s.get(f'https://analyticsadmin.googleapis.com/v1beta/properties/{prop}/customDimensions?pageSize=200').json().get('customDimensions', [])
    return (param, SC) in {(d['parameterName'], d['scope']) for d in r}
if not has():
    print('RESULT: NOT_FOUND'); sys.exit(0)
acc = GA_ACCOUNT.split('/')[1]
t = c.new_tab(f'https://analytics.google.com/analytics/web/?authuser=0#/a{acc}p{prop}/admin/customdefinitions/hub', profile='Profile 1')
J = c.js_json
try:
    c.google_relogin(t); c.front(t)
    for _ in range(30):
        if '맞춤 측정기준 만들기' in J(t, "return document.body.innerText"): break
        time.sleep(1)
    print('row', J(t, f"""const r=[...document.querySelectorAll('mat-row')].find(r=>{{const c=[...r.querySelectorAll('mat-cell')].map(x=>x.innerText.trim());return c.includes('{LABEL}')&&c.includes('{param}')}});
if(!r)return 'NF';r.querySelector('button[aria-label="행 메뉴"]').click();return 'ok'""")); time.sleep(1.5)
    print('menu', J(t, "const b=[...document.querySelectorAll('[role=menuitem]')].find(b=>b.innerText.trim()=='보관');if(!b)return 'NF';b.click();return 'ok'")); time.sleep(2)
    print('confirm', J(t, "const d=document.querySelector('mat-dialog-container,[role=dialog]');if(!d)return 'NF';[...d.querySelectorAll('button')].find(b=>b.innerText.trim()=='보관처리').click();return 'ok'")); time.sleep(4)
finally:
    c.close_tab(t)
print('RESULT:', 'FAIL' if has() else 'OK')
