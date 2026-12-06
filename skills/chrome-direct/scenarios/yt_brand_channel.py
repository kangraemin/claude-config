#!/usr/bin/env python3
"""[유튜브] 기존 구글 계정 아래 브랜드 채널 새로 만들기 (12/01 Idol Unscripted 실제 흐름).

  yt_brand_channel.py --profile "Profile 1" --name "Idol Unscripted" --handle idolunscripted [--submit]

흐름: youtube.com/account → '새 채널 만들기'(또는 '채널 추가 또는 관리' → '채널 만들기')
  → '내 프로필' 창의 이름·핸들 칸(tp-yt-paper-input) → 핸들 초록 체크 → '채널 만들기'.
- 칸은 페이지 안에서 focus+select+insertText와 input 이벤트로 넣는다(화면이 가려져도 됨).
- 만든 뒤 https://www.youtube.com/@<handle> 제목이 이름과 같으면 OK.
Exit 0 OK, 1 실패. 마지막 줄 RESULT:.
"""
import argparse, html, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chromectl as c

ap = argparse.ArgumentParser()
ap.add_argument("--profile", default="Profile 1")
ap.add_argument("--name", required=True)
ap.add_argument("--handle", required=True)
ap.add_argument("--submit", action="store_true")
a = ap.parse_args()


def exists():
    r = subprocess.run(["curl", "-sL", f"https://www.youtube.com/@{a.handle}", "-H", "Accept-Language: en"], capture_output=True, text=True)
    return f"<title>{a.name} - YouTube" in html.unescape(r.stdout)


if exists():
    print(f"RESULT: EXISTS @{a.handle}"); sys.exit(0)
m = c.new_tab("https://www.youtube.com/account", profile=a.profile)
time.sleep(6); c.front(m)
CLICK = "(t=>{const b=[...document.querySelectorAll('a,button,tp-yt-paper-button,yt-formatted-string')].filter(b=>b.offsetParent!==null&&b.innerText.trim()==t).pop();if(!b)return 'no';b.click();return 'ok'})"
if c.run_js(m, CLICK + "('새 채널 만들기')") != "ok":
    c.run_js(m, CLICK + "('채널 추가 또는 관리')"); time.sleep(4)
    c.run_js(m, CLICK + "('채널 만들기')")
time.sleep(4)
import json
# 화면이 다른 앱에 가려져도 되게 실제 키입력 대신 페이지 안 insertText로 넣는다(12/03 놀람민국에서 확인).
FILL = "(v=>{const I=[...document.querySelectorAll('tp-yt-paper-input input')];if(I.length<2)return 'no-form';I.slice(0,2).forEach((i,k)=>{i.focus();i.select();document.execCommand('insertText',false,v[k]);if(i.value!==v[k])Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(i,v[k]);i.dispatchEvent(new InputEvent('input',{bubbles:true,composed:true,data:v[k],inputType:'insertText'}));i.dispatchEvent(new Event('change',{bubbles:true,composed:true}));i.blur()});return JSON.stringify(I.slice(0,2).map(i=>i.value))})"
got = c.run_js(m, FILL + "(" + json.dumps([a.name, a.handle]) + ")")
if got != json.dumps([a.name, a.handle], ensure_ascii=False, separators=(",", ":")):
    print("RESULT: FAIL 칸 입력", got); sys.exit(1)
# 핸들 검사가 끝나 '채널 만들기'가 켜질 때까지 기다린다(12/06 꺼진 채 눌러 FAIL).
BTN = "(()=>{const b=[...document.querySelectorAll('button')].filter(b=>b.offsetParent!==null&&b.innerText.trim()==='채널 만들기').pop();if(!b)return 'none';const e=[...document.querySelectorAll('*')].find(x=>x.children.length==0&&/사용할 수 없습니다/.test(x.textContent||''));return (b.disabled||b.getAttribute('aria-disabled')==='true')?(e?'taken':'off'):'on'})()"
st = 'off'
for _ in range(15):
    time.sleep(2); st = c.run_js(m, BTN)
    if st in ('on', 'taken'): break
if st != 'on':
    print("RESULT: FAIL 핸들", st); sys.exit(1)
print("칸:", c.run_js(m, "JSON.stringify([...document.querySelectorAll('tp-yt-paper-input input')].map(i=>i.value))"))
if not a.submit:
    print("RESULT: DRY"); sys.exit(0)
c.run_js(m, "(()=>{const b=[...document.querySelectorAll('button, tp-yt-paper-button')].filter(b=>b.offsetParent!==null&&b.innerText.trim()==='채널 만들기').pop();b&&b.click();return 1})()")
ok = False
for _ in range(8):  # 만든 직후 1분쯤은 404가 뜬다
    time.sleep(12); ok = exists()
    if ok: break
print("화면:", c.run_js(m, "location.href+' | '+document.body.innerText.slice(0,200)"))
print(f"RESULT: {'OK' if ok else 'FAIL'} @{a.handle}")
sys.exit(0 if ok else 1)
