"""gh CLI 토큰이 만료됐을 때 기기 로그인(device flow)을 실제 Chrome으로 끝낸다.
사용: python3 gh_device_login.py [--profile "Profile 1"]
마지막 줄 RESULT: OK <계정> | FAIL <이유> | BLOCKED <사람 몫>"""
import os, pty, re, subprocess, sys, time, select, argparse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chromectl as c
ap = argparse.ArgumentParser(); ap.add_argument("--profile", default="Profile 1"); a = ap.parse_args()
pid, fd = pty.fork()
if pid == 0:
    os.environ["GH_BROWSER"] = "true"; os.environ["BROWSER"] = "true"
    os.execvp("gh", ["gh", "auth", "login", "-h", "github.com", "-p", "https", "-w", "--skip-ssh-key"])
buf = ""; code = None; t0 = time.time()
while time.time() - t0 < 40 and not code:
    r, _, _ = select.select([fd], [], [], 1)
    if r:
        try: buf += os.read(fd, 4096).decode("utf-8", "ignore")
        except OSError: break
        if "\x1b[6n" in buf: os.write(fd, b"\x1b[1;1R"); buf = buf.replace("\x1b[6n", "")
        if "(Y/n)" in buf and "_yn" not in globals(): _yn = 1; os.write(fd, b"Y\r")
        m = re.search(r"code:\s*([A-Z0-9]{4}-[A-Z0-9]{4})", re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", buf))  # gh가 코드에 색상 코드를 붙인다(12/03)
        if m: code = m.group(1)
        if "Press Enter" in buf: os.write(fd, b"\n")
if not code: print(buf[-500:]); print("RESULT: FAIL no device code"); sys.exit(1)
time.sleep(1); os.write(fd, b"\n")
print("CODE", code, flush=True)
tab = c.new_tab("https://github.com/login/device", profile=a.profile)
time.sleep(4)
txt = c.page_text(tab)
if "Sign in" in txt and "Username or email" in txt:
    c.close_tab(tab); print("RESULT: BLOCKED github 로그아웃 상태(" + a.profile + ")"); sys.exit(2)
# 12/03: 새 탭이 먼저 계정 선택(select_account)을 띄운다 → Continue로 넘긴 뒤 코드 칸에 넣는다
FILL = """const v=%r.replace('-','');const ins=[...document.querySelectorAll('input[name^="user-code-"], input#user-code-0, input[type=text]')].filter(i=>i.offsetParent);
const set=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;
if(ins.length>=8){ins.slice(0,8).forEach((i,k)=>{set.call(i,v[k]);i.dispatchEvent(new Event('input',{bubbles:true}))});}else if(ins[0]){set.call(ins[0],%r);ins[0].dispatchEvent(new Event('input',{bubbles:true}))}
return ins.length;""" % (code, code)
CONT = "const b=[...document.querySelectorAll('button,input[type=submit]')].find(b=>/^\\s*(Continue|계속)\\s*$/.test(b.innerText||b.value));if(b)b.click();return !!b;"
for _ in range(6):
    txt = c.page_text(tab)
    if re.search(r"Authorize GitHub CLI|Confirm access", txt): break
    if "Enter the code" in txt:
        c.js_json(tab, FILL)
    c.js_json(tab, CONT); time.sleep(4)
# sudo 모드 'Confirm access'(GitHub Mobile 승인)가 뜨면 폰 승인을 최대 5분 기다린다. 시간 초과면 Retry를 눌러 다시 보낸다(12/03)
t2 = time.time(); _said = False
while time.time() - t2 < 300:
    time.sleep(3); txt = c.page_text(tab)
    if "Confirm access" not in txt: break
    if not _said: print("NEED_MOBILE 휴대폰 GitHub 앱에서 로그인 승인", flush=True); _said = True
    if re.search(r"timed out|could not verify", txt, re.I):
        c.js_json(tab, "const b=[...document.querySelectorAll('button,a')].find(b=>/^\\s*Retry\\s*$/.test(b.innerText));if(b)b.click();return !!b;")
        time.sleep(5)
for _ in range(10):
    time.sleep(3); txt = c.page_text(tab)
    if re.search(r"Authorize github", txt, re.I):
        # 12/03: Authorize 버튼은 탭이 화면 앞에 있어야 켜진다 → rclick(탭을 앞으로 + 실제 마우스 클릭)
        st = c.js_json(tab, "const b=[...document.querySelectorAll('button')].find(b=>/^\\s*Authorize/.test(b.innerText));return b?(b.disabled?'disabled':'enabled'):'none';")
        print("AUTH_BTN", st, flush=True)
        try: c.rclick(tab, text="Authorize github")
        except Exception as e: print("rclick", e, flush=True)
    if re.search(r"device is now connected|Congratulations|all set", txt, re.I): break
    # 12/03: Authorize를 누른 뒤에 sudo 'Confirm access'가 뜬다 → 'Use GitHub Mobile'을 누르고 폰 승인을 최대 5분 기다린다
    if "Confirm access" in txt:
        print("NEED_MOBILE 휴대폰 GitHub 앱에서 로그인 승인", flush=True)
        c.js_json(tab, "const b=[...document.querySelectorAll('button,a')].find(b=>/Use GitHub Mobile|^\\s*Retry\\s*$/.test(b.innerText));if(b)b.click();return !!b;")
        t3 = time.time()
        while time.time() - t3 < 300:
            time.sleep(3); txt = c.page_text(tab)
            if "Confirm access" not in txt: break
            if re.search(r"timed out|could not verify", txt, re.I):
                c.js_json(tab, "const b=[...document.querySelectorAll('button,a')].find(b=>/^\\s*Retry\\s*$/.test(b.innerText));if(b)b.click();return !!b;")
                time.sleep(5)
t1 = time.time()
while time.time() - t1 < 30:
    r, _, _ = select.select([fd], [], [], 1)
    if r:
        try: buf += os.read(fd, 4096).decode("utf-8", "ignore")
        except OSError: break
c.close_tab(tab)
st = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True).stdout + subprocess.run(["gh", "auth", "status"], capture_output=True, text=True).stderr
m = re.search(r"Logged in to github.com account (\S+)", st)
print("RESULT: OK " + m.group(1) if m else "RESULT: FAIL " + txt[:200].replace("\n", " "))
