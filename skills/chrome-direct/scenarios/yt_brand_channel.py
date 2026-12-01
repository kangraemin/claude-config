#!/usr/bin/env python3
"""[유튜브] 기존 구글 계정 아래 브랜드 채널 새로 만들기 (12/01 Idol Unscripted 실제 흐름).

  yt_brand_channel.py --profile "Profile 1" --name "Idol Unscripted" --handle idolunscripted [--submit]

흐름: youtube.com/account → '새 채널 만들기'(또는 '채널 추가 또는 관리' → '채널 만들기')
  → '내 프로필' 창의 이름·핸들 칸(tp-yt-paper-input) → 핸들 초록 체크 → '채널 만들기'.
- 칸은 JS value 대입이 안 먹는다. focus+select 후 실제 키입력(rtype)으로 넣는다.
- 만든 뒤 https://www.youtube.com/@<handle> 제목이 이름과 같으면 OK.
Exit 0 OK, 1 실패. 마지막 줄 RESULT:.
"""
import argparse, subprocess, sys, time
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
    return f"<title>{a.name} - YouTube" in r.stdout


if exists():
    print(f"RESULT: EXISTS @{a.handle}"); sys.exit(0)
m = c.new_tab("https://www.youtube.com/account", profile=a.profile)
time.sleep(6); c.front(m)
CLICK = "(t=>{const b=[...document.querySelectorAll('a,button,tp-yt-paper-button,yt-formatted-string')].filter(b=>b.offsetParent!==null&&b.innerText.trim()==t).pop();if(!b)return 'no';b.click();return 'ok'})"
if c.run_js(m, CLICK + "('새 채널 만들기')") != "ok":
    c.run_js(m, CLICK + "('채널 추가 또는 관리')"); time.sleep(4)
    c.run_js(m, CLICK + "('채널 만들기')")
time.sleep(4)
for idx, val in ((0, a.name), (1, a.handle)):
    c.run_js(m, f"(()=>{{const i=[...document.querySelectorAll('tp-yt-paper-input input')][{idx}];i.focus();i.select&&i.select();return 1}})()")
    time.sleep(0.5); c.rtype(value=val); time.sleep(1.5)
time.sleep(3)
print("칸:", c.run_js(m, "JSON.stringify([...document.querySelectorAll('tp-yt-paper-input input')].map(i=>i.value))"))
if not a.submit:
    print("RESULT: DRY"); sys.exit(0)
c.run_js(m, "(()=>{const b=[...document.querySelectorAll('button, tp-yt-paper-button')].filter(b=>b.offsetParent!==null&&b.innerText.trim()==='채널 만들기').pop();b&&b.click();return 1})()")
time.sleep(12)
ok = exists()
print(f"RESULT: {'OK' if ok else 'FAIL'} @{a.handle}")
sys.exit(0 if ok else 1)
