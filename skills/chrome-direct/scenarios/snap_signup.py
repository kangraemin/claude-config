#!/usr/bin/env python3
"""[스냅챗] 새 계정 가입 (12/01 Idol Unscripted). 그 페르소나 Chrome 프로필에서.

  snap_signup.py --profile "Profile 18" --first "Idol" --last "Unscripted" --user idolunscripted \
      --pw-env IDOLUNSCRIPTED_SNAP_PASSWORD [--submit]

흐름: accounts.snapchat.com/v2/signup 1/3단계(이름·성·생일·아이디·비번) → '동의 및 계속'
  → 2/3 이메일(gmail 주소면 'Google 계정으로 가입하기' iframe 버튼 → 구글 로그인 팝업에
     이메일 입력 → 패스키는 chromectl.google_relogin) → 3/3 패스키 생성 '건너뛰기' → /v2/welcome.
  2단계 이후는 12/01 손으로 이어 갔다(아래 --submit은 1단계까지).
- 칸은 실제 키입력(rtype)으로 넣는다. 생일은 ~/Documents/oguri-works/개인정보.md.
- 비번은 --pw-env 값(~/.claude/.env), 없으면 만들어 저장. 출력하지 않는다.
Exit 0 OK, 1 실패. 마지막 줄 RESULT:.
"""
import argparse, re, secrets, string, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chromectl as c

ap = argparse.ArgumentParser()
ap.add_argument("--profile", required=True)
ap.add_argument("--first", required=True)
ap.add_argument("--last", default="")
ap.add_argument("--user", required=True)
ap.add_argument("--pw-env", required=True)
ap.add_argument("--submit", action="store_true")
a = ap.parse_args()
ENV = Path.home() / ".claude/.env"


def env_get(k):
    for l in ENV.read_text().splitlines():
        if l.startswith(k + "="):
            return l.split("=", 1)[1].strip()


pw = env_get(a.pw_env)
if not pw:
    pw = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(14)) + "#7"
    with ENV.open("a") as f:
        f.write(f"\n{a.pw_env}={pw}\n")

bd = re.search(r"생년월일\D*(\d{4})\D+(\d{1,2})\D+(\d{1,2})", (Path.home() / "Documents/oguri-works/개인정보.md").read_text())
y, mo, d = (int(x) for x in bd.groups())

m = c.new_tab("https://accounts.snapchat.com/v2/signup", profile=a.profile)
time.sleep(8)
c.front(m)


def put(sel, val):
    c.rclick(m, sel=sel); time.sleep(0.3)
    c.run_js(m, f"(()=>{{const i=document.querySelector('{sel}');i.select&&i.select();return 1}})()")
    subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 51'])
    c.rtype(value=val); time.sleep(0.6)


put("#firstname", a.first)
if a.last:
    put("#lastName", a.last)
# 월 선택칸은 JS로 값을 넣어도 React 상태가 안 바뀐다(12/01 겪음) → focus 후 숫자 키입력(타입어헤드)
c.run_js(m, "(()=>{document.querySelector('#month').focus();return 1})()")
time.sleep(0.5); c.rtype(value=str(mo)); time.sleep(1)
put("#day", str(d)); put("#year", str(y))
put("#username", a.user); put("#password", pw)
time.sleep(3)
print("칸:", c.run_js(m, "JSON.stringify([...document.querySelectorAll('input,select')].filter(i=>i.offsetWidth>0&&i.type!='password').map(i=>i.value))"))
print("화면:", c.page_text(m)[:400].replace("\n", " | "))
if not a.submit:
    print("RESULT: DRY"); sys.exit(0)
c.run_js(m, "(()=>{const b=[...document.querySelectorAll('button')].find(b=>b.innerText.trim()=='동의 및 계속');b&&b.click();return 1})()")
time.sleep(10)
print("다음 화면:", c.page_text(m)[:600].replace("\n", " | "))
print("주소:", c.run_js(m, "location.href"))
print("RESULT: STEP1_SUBMITTED")
