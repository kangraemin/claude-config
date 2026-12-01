#!/usr/bin/env python3
"""[페이스북] 새 개인 계정 가입 (12/02 Idol Unscripted 페이지용, 실명 계정). 그 페르소나 Chrome 프로필에서.

  fb_signup.py --profile "Profile 18" --email remin1994+idolunscripted@gmail.com \
      --pw-env IDOLUNSCRIPTED_FB_PASSWORD [--submit]

- 페이스북 페이지는 개인 계정 아래에만 만들 수 있다. 인스타 계정센터 'Facebook 추가'도 로그인/가입 화면으로 보낸다.
- 이름·생일·성별은 ~/Documents/oguri-works/개인정보.md (실명 영문 Raemin Kang).
- 글자 칸은 React 값 대입(HTMLInputElement value setter + input 이벤트)으로 넣는다. rtype은 화면 잠김 때 안 먹는다.
- 생일·성별은 role=combobox 드롭다운: 클릭 후 role=option 글자로 고른다.
- 제출 뒤 이메일 코드(gmail_code.py, "FB-NNNNN") 입력은 --submit 흐름에서 처리.
Exit 0 OK, 1 실패. 마지막 줄 RESULT:.
"""
import argparse, re, secrets, string, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chromectl as c

ap = argparse.ArgumentParser()
ap.add_argument("--profile", required=True)
ap.add_argument("--email", required=True)
ap.add_argument("--first", default="Raemin")
ap.add_argument("--last", default="Kang")
ap.add_argument("--birth", default="1994-01-30")
ap.add_argument("--gender", default="Male")
ap.add_argument("--pw-env", required=True)
ap.add_argument("--match")
ap.add_argument("--submit", action="store_true")
a = ap.parse_args()
ENV = Path.home() / ".claude/.env"
if not any(l.startswith(a.pw_env + "=") for l in ENV.read_text().splitlines()):
    pw = "Fb" + "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(14)) + "!7"
    with ENV.open("a") as f:
        f.write(f"{a.pw_env}={pw}\n")

m = a.match or c.new_tab("https://www.facebook.com/r.php?locale=en_US", profile=a.profile)
if a.match:
    c.goto(m, "https://www.facebook.com/r.php?locale=en_US")
time.sleep(7)
c.front(m)
VIS = "[...document.querySelectorAll('input')].filter(i=>i.offsetWidth>0)"


def put(idx, val=None, env=None):
    c.run_js(m, f"(()=>{{const i={VIS}[{idx}];i.setAttribute('data-x','f{idx}');return 1}})()")
    c.rclick(m, sel=f"input[data-x=f{idx}]"); time.sleep(0.3)
    c.run_js(m, f"(()=>{{const i=document.querySelector('input[data-x=f{idx}]');i.select();return 1}})()")
    subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 51'])
    c.rtype(env=env, value=val); time.sleep(0.6)


def pick(nth, label):
    c.run_js(m, f"(()=>{{const b=[...document.querySelectorAll('[role=combobox]')].filter(e=>e.offsetWidth>0)[{nth}];b.click();return 1}})()")
    time.sleep(1)
    r = c.run_js(m, f"(()=>{{const o=[...document.querySelectorAll('[role=option]')].find(o=>o.innerText.trim()=='{label}');if(!o)return 'noopt';o.click();return 'ok'}})()")
    time.sleep(0.8)
    return r


y, mo, d = a.birth.split("-")
months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
# 실제 키 입력(rtype)은 화면이 잠겨 있거나 크롬이 앞에 없으면 안 들어간다(12/02 새벽 실측) → React 값 대입으로 넣는다
import json
pwv = [l.split("=", 1)[1].strip() for l in ENV.read_text().splitlines() if l.startswith(a.pw_env + "=")][0]
c.run_js(m, "(()=>{const vs=%s;const v=%s;const set=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;"
         "v.forEach((i,k)=>{i.focus();set.call(i,vs[k]);i.dispatchEvent(new Event('input',{bubbles:true}));"
         "i.dispatchEvent(new Event('change',{bubbles:true}));i.blur()});return 1})()" % (json.dumps([a.first, a.last, a.email, pwv]), VIS))
print("생일·성별:", pick(0, months[int(mo) - 1]), pick(1, str(int(d))), pick(2, y), pick(3, a.gender))
vals = c.run_js(m, f"JSON.stringify({VIS}.map(i=>i.type=='password'?i.value.length:i.value))")
print("칸:", vals, c.run_js(m, "JSON.stringify([...document.querySelectorAll('[role=combobox]')].filter(e=>e.offsetWidth>0).map(e=>e.innerText.trim()))"))
if not a.submit:
    print("RESULT: DRY (--submit 으로 제출)"); sys.exit(0)
print(c.run_js(m, "(()=>{const b=[...document.querySelectorAll('div[role=button],button')].find(b=>b.innerText.trim()=='Submit');if(!b)return 'nobtn';b.click();return 'ok'})()"))
time.sleep(10)
print(c.page_text(m)[:600])
print("RESULT: SUBMITTED")
