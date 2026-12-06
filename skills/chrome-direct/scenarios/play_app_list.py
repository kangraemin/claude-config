"""Usage: play_app_list.py

Google Play Console '모든 앱' 목록을 읽어 앱별 이름·상태·업데이트 상태를 보여 준다. 아무것도 누르지 않는다.
Pre: Chrome Profile 1 = remin1994@gmail.com 로그인. 화면 조작인 이유: Play는 서비스 계정 키가 없다.
Gotcha: Angular라 백그라운드 탭에서 안 그려짐 → c.shot으로 앞으로 띄운 뒤 읽는다.
RESULT: 앱 목록 텍스트 + 앱 ID(주소의 app/<ID>)
"""
import os, re, tempfile, time
from _common import c, js, parser, tab

ap = parser("Play Console app list status")
a = ap.parse_args()
png = os.path.join(tempfile.gettempdir(), "play_app_list.png")

with tab("https://play.google.com/console/u/0/developers", a) as tid:
    for _ in range(3):
        c.shot(tid, png); time.sleep(8)
        txt = js(tid, "return document.body.innerText")
        if "개발자 계정 선택" in txt:
            js(tid, "const e=document.querySelector('developer-item'); if(e) e.click(); return 1"); continue
        if "앱 이름" in txt or "모든 앱" in txt:
            break
    rows = js(tid, """return [...document.querySelectorAll('a[href*="/app/"]')].map(a=>{
      const r=a.closest('[role=row],tr,ess-table-row,.row')||a; return (a.href.match(/developers\\/(\\d+)\\/app\\/(\\d+)/)||[]).slice(1).join(' ')+' | '+r.innerText.replace(/\\s+/g,' ').trim()})""")
    seen = set()
    for r in rows:
        if r not in seen and '최종 업데이트' in r:
            seen.add(r); print(r)
    if not rows:
        i = txt.find("앱 이름"); print(txt[i:i + 3000] if i >= 0 else txt[:3000])
