#!/usr/bin/env python3
"""[인스타] 새 계정 이메일 가입 (12/01 Idol Unscripted 실제 흐름). 새 Chrome 프로필에서.

  ig_signup.py --profile "Profile 18" --email remin1994+idolunscripted@gmail.com \
      --name "Idol Unscripted" --user idolunscripted --pw-env IDOLUNSCRIPTED_IG_PASSWORD [--submit]

흐름: /accounts/emailsignup/ → 이메일·비번·생년월일(개인정보.md)·이름·사용자 이름
  → 제출 → 약관 6개 스위치(모두 동의 글자 클릭은 안 켜짐, 스위치를 하나씩 click) → 동의
  → 이메일 6자리(gmail_code.py, 제목 "NNNNNN is your Instagram code") → 계속 → 홈.
주의(실제로 겪음):
- 새 프로필은 'Apple Events 자바스크립트 허용'이 꺼져 있다. 창을 닫고 Preferences의
  browser.allow_javascript_apple_events=true 를 쓴 뒤 다시 연다(이 스크립트가 처음에 해 둔다).
- 숨은 input 이 여러 개라 칸은 '보이는 것(offsetWidth>0)'으로 고른다. 코드 칸도 마지막 보이는 input.
- 사용자 이름 칸은 자동 추천이 앞에 붙는다 → 전체 선택·지우기 후 입력.
- 비번은 --pw-env 값(~/.claude/.env), 없으면 만들어 저장. 출력하지 않는다.
Exit 0 OK, 1 실패. 마지막 줄 RESULT:.
"""
import argparse, json, os, re, secrets, string, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chromectl as c

ap = argparse.ArgumentParser()
ap.add_argument("--profile", required=True)
ap.add_argument("--email", required=True)
ap.add_argument("--name", required=True)
ap.add_argument("--user", required=True)
ap.add_argument("--pw-env", required=True)
ap.add_argument("--submit", action="store_true")
a = ap.parse_args()
ENV = Path.home() / ".claude/.env"
HERE = Path(__file__).resolve().parent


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

pref = Path.home() / f"Library/Application Support/Google/Chrome/{a.profile}/Preferences"
if pref.exists():
    p = json.loads(pref.read_text())
    if not p.get("browser", {}).get("allow_javascript_apple_events"):
        print("프로필 JS 허용이 꺼져 있음: 그 프로필 창을 닫고 다시 실행 (Preferences 수정은 창이 닫힌 상태에서만 남는다)")
        p.setdefault("browser", {})["allow_javascript_apple_events"] = True
        pref.write_text(json.dumps(p))

m = c.new_tab("https://www.instagram.com/accounts/emailsignup/", profile=a.profile)
time.sleep(8)
c.front(m)
VIS = "[...document.querySelectorAll('input')].filter(i=>i.offsetWidth>0)"


def put(idx, val):
    c.run_js(m, f"(()=>{{const i={VIS}[{idx}];i.setAttribute('data-x','f{idx}');return 1}})()")
    c.rclick(m, sel=f"input[data-x=f{idx}]"); time.sleep(0.3)
    c.run_js(m, f"(()=>{{const i=document.querySelector('input[data-x=f{idx}]');i.select();return 1}})()")
    subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 51'])
    c.rtype(value=val); time.sleep(0.8)


# 보이는 칸 순서: 이메일, 비번, 이름, 사용자 이름
put(0, a.email); put(1, pw); put(2, a.name); put(3, a.user); time.sleep(3)
for lab, val in (("연도 선택", str(y)), ("월 선택", f"{mo}월"), ("일 선택", str(d))):
    c.run_js(m, f"(()=>{{document.querySelector('[aria-label=\"{lab}\"]').click();return 1}})()"); time.sleep(1.2)
    c.run_js(m, f"(()=>{{const o=[...document.querySelectorAll('[role=option]')].find(o=>o.innerText.trim()=='{val}');o&&o.click();return 1}})()"); time.sleep(1)
vals = c.run_js(m, f"JSON.stringify({VIS}.map(i=>i.type=='password'?'***':i.value))")
print("칸:", vals)
if not a.submit:
    print("RESULT: DRY (--submit 으로 제출)"); sys.exit(0)

BTN = "(t=>{const b=[...document.querySelectorAll('div[role=button],button')].find(b=>b.innerText.trim()==t);if(!b)return 'nobtn';b.click();return 'ok'})"
c.run_js(m, BTN + "('제출')"); time.sleep(10)
c.run_js(m, "(()=>{[...document.querySelectorAll('input[type=checkbox],[role=switch]')].forEach(x=>{if(!(x.checked??x.getAttribute('aria-checked')=='true'))x.click()});return 1})()")
time.sleep(1); c.run_js(m, BTN + "('동의')"); time.sleep(12)
r = subprocess.run([sys.executable, str(HERE / "gmail_code.py"), f"to:{a.email}", "--newer", "30m", "--pattern", r"(\d{6})"],
                   capture_output=True, text=True, timeout=300)
code = re.search(r"CODE (\d{6})", r.stdout)
if not code:
    print("RESULT: FAIL 인증 메일 못 찾음"); sys.exit(1)
c.run_js(m, f"(()=>{{const i={VIS}.pop();i.setAttribute('data-x','code');return 1}})()")
c.rclick(m, sel="input[data-x=code]"); time.sleep(0.4); c.rtype(value=code.group(1)); time.sleep(1)
c.run_js(m, BTN + "('계속')"); time.sleep(15)
c.run_js(m, BTN + "('나중에 하기')")
txt = c.page_text(m)
ok = a.user in txt and "emailsignup" not in c.run_js(m, "location.href")
print(f"RESULT: {'OK' if ok else 'FAIL'} {a.user}")
sys.exit(0 if ok else 1)
