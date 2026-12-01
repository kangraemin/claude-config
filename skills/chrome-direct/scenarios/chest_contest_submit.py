"""사랑의열매 배분사업 아이디어 공모전(www.chest-contest.co.kr) 개인 제안접수 — 비회원 폼(로그인 없음).

python3 chest_contest_submit.py --info ~/Documents/oguri-works/개인정보.md --pw-env CHEST_CONTEST_PW_KR \
    --title "제안 제목" --file 제안서.pdf --shot-dir d [--survey B] [--profile "Profile 1"] [--submit --contest-id <id>]
python3 chest_contest_submit.py confirm --info ... --pw-env ... --shot-dir d   # 접수확인만

순서(2026-11-18 chest-idea-2027 강래민):
1. receive_intro → receive_agree: 필수 동의 4개(#agree-all) + '동의합니다' 자동 + 성명(writer) → 접수하기
2. receive.asp: 참여 경로 체크(survey_A~H, 기본 B=포털사이트검색) · 참가구분 개인(tp1) · 성명 · 생년월일(birth1 readonly) ·
   휴대폰(mobile1~3) · 이메일(email1/2) · 제안 제목(subject) · 비밀번호 4자리(password1/2) · 자동등록 방지(화면 숫자 그대로) ·
   제안서 파일 #filename(hwp|pdf만, 동의서 #filename2는 팀 전용)
3. dry-run은 값 확인 + 캡처까지. --submit은 페이지 세계에서 jQuery submit → receiveOk.asp AJAX 응답 'ok'면 alert 후 confirm.asp로 이동
   ('duo'=중복 접수, '1Il1lIl'=자동등록 방지 틀림, 'end'=마감)
4. confirm.asp에 성명·휴대폰(숫자만)·비밀번호 → confirmOk.asp 접수 내역 캡처(개인정보 가림) + 첨부 링크 있으면 받아 SHA256 대조
비밀번호는 --pw-env 이름으로 ~/.claude/.env에 둔다(없으면 4자리 숫자로 만들어 넣음). 값은 출력하지 않는다.
주의(11/18 김은미 idx=181): confirm.png·confirm-file.png에 크롬 '비밀번호 저장' 팝업(오른쪽 위, 휴대폰 번호 노출)이 찍힌다 — 커밋 전 그 칸을 가린다.
김은미: --profile 'Profile 16' --info ~/Documents/oguri-works/개인정보-김은미.md --pw-env CHEST_CONTEST_PW_EM
"""
import argparse, hashlib, json, os, re, secrets, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chromectl as c  # noqa: E402

BASE = "https://www.chest-contest.co.kr"
ENV = Path.home() / ".claude/.env"
JOBS = Path("/Users/ram/programming/vibecoding/공모전/_radar/jobs")


def out(status, **kw):
    print(json.dumps(kw, ensure_ascii=False, indent=1))
    print("RESULT:", status, kw.get("msg", ""))
    sys.exit({"OK": 0, "SUBMITTED": 0, "READY": 0, "FOUND": 0, "FAIL": 1}.get(status, 2))


def pw_get(name):
    for l in ENV.read_text().splitlines():
        if l.startswith(name + "="):
            return l.split("=", 1)[1].strip()
    p = "".join(secrets.choice("123456789") for _ in range(4))
    with ENV.open("a") as f:
        f.write(f"\n{name}={p}\n")
    return p


def info(md):
    t = Path(md).expanduser().read_text()
    g = lambda k: re.search(r"^- " + k + r":?\s*(.+)$", t, re.M).group(1).strip()  # noqa: E731
    ph = re.search(r"(01\d)-?(\d{3,4})-?(\d{4})", g("휴대폰")).groups()
    return dict(name=re.match(r"[가-힣]{2,4}", g("이름")).group(0),
                birth=re.search(r"\d{4}-\d{2}-\d{2}", g("생년월일")).group(0), ph=ph,
                email=re.search(r"[\w.+-]+@[\w.-]+\w", g("이메일")).group(0))


def main_js(tid, code):
    c.js_json(tid, "const s=document.createElement('script');s.textContent=" + json.dumps(code) + ";document.head.appendChild(s);return 1")


MASK = r"""(function(V){const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
while(n=w.nextNode()){let t=n.nodeValue;for(const v of V){if(v&&t.includes(v))t=t.split(v).join('●'.repeat(Math.min(v.length,6)))}n.nodeValue=t}
document.querySelectorAll('input').forEach(i=>{if(V.some(v=>v&&i.value.includes(v)))i.value='●●●●'})})"""


def mask(tid, I):
    vals = [I["email"], I["email"].split("@")[0], I["birth"], "-".join(I["ph"]), "".join(I["ph"]), I["ph"][1], I["ph"][2]]
    c.js_json(tid, MASK + "(" + json.dumps(vals) + ");return 1")


def confirm(tid, I, pw, shot_dir, fsha=None):
    c.goto(tid, f"{BASE}/confirm.asp"); time.sleep(3)
    c.js_json(tid, "const f=document.forms['form_login'];f.name.value=" + json.dumps(I["name"]) + ";f.mobile.value=" + json.dumps("".join(I["ph"]))
              + ";f.password.value=" + json.dumps(pw) + ";return 1")
    main_js(tid, "window.alert=m=>{document.documentElement.dataset.al=(document.documentElement.dataset.al||'')+m+'||'};if(sendConfirm())document.forms['form_login'].submit();")
    time.sleep(5)
    r = c.js_json(tid, r"""const m=document.querySelector('.content_box01')||document.body;return {url:location.href,al:document.documentElement.dataset.al||'',
text:m.innerText.replace(/\s+/g,' ').slice(0,3000),edit:[...document.querySelectorAll('a')].map(a=>a.getAttribute('href')||'').filter(h=>/confirm_edit\.asp/.test(h))}""") or {}
    h = None
    if r.get("edit"):  # 목록 → 제목(confirm_edit.asp) 화면의 filedownload.asp 첨부를 받아 해시(11/18 확인)
        if shot_dir:
            Path(shot_dir).mkdir(parents=True, exist_ok=True); mask(tid, I); c.shot(tid, str(Path(shot_dir) / "confirm.png"))
        c.goto(tid, BASE + "/" + r["edit"][-1].lstrip("/")); time.sleep(4)
        r["links"] = c.js_json(tid, r"""return [...document.querySelectorAll('a')].map(a=>({t:a.innerText.trim(),h:a.getAttribute('href')||''})).filter(a=>/filedownload\.asp/.test(a.h))""") or []
    if r.get("links"):
        c.js_json(tid, r"""const d=document.documentElement;delete d.dataset.h;fetch(""" + json.dumps(r["links"][0]["h"]) + r""",{credentials:'same-origin'}).then(r=>r.arrayBuffer()).then(b=>crypto.subtle.digest('SHA-256',b).then(h=>{d.dataset.h=[...new Uint8Array(h)].map(x=>x.toString(16).padStart(2,'0')).join('')})).catch(e=>d.dataset.h='ERR');return 1""")
        for _ in range(40):
            h = c.js_json(tid, "return document.documentElement.dataset.h||null")
            if h:
                break
            time.sleep(1)
    mask(tid, I)
    shot = None
    if shot_dir:
        Path(shot_dir).mkdir(parents=True, exist_ok=True)
        shot = str(Path(shot_dir) / "confirm-file.png"); c.shot(tid, shot)
    t = r.get("text", "")
    for v in [I["email"], "".join(I["ph"]), I["ph"][1] + I["ph"][2], I["birth"]]:
        t = t.replace(v, "●●●●")
    return dict(url=r.get("url"), alerts=r.get("al"), text=t, links=r.get("links"), server_sha256=h, local_sha256=fsha, shot=shot)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", default="entry", choices=["entry", "confirm"])
    ap.add_argument("--info", required=True); ap.add_argument("--pw-env", required=True)
    ap.add_argument("--title"); ap.add_argument("--file"); ap.add_argument("--survey", default="B")
    ap.add_argument("--shot-dir"); ap.add_argument("--profile", default="Profile 1")
    ap.add_argument("--submit", action="store_true"); ap.add_argument("--contest-id"); ap.add_argument("--keep-tab", action="store_true")
    a = ap.parse_args()
    I = info(a.info); pw = pw_get(a.pw_env)
    tid = c.new_tab(f"{BASE}/receive_intro.asp?tp=contest_1", a.profile)
    try:
        time.sleep(3)
        if a.mode == "confirm":
            r = confirm(tid, I, pw, a.shot_dir)
            out("FOUND" if a.title is None or (a.title[:15] in r["text"]) else "NOT_FOUND", **r)
        fpath = Path(a.file).resolve(); fsha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        if not re.search(r"\.(hwp|pdf)$", fpath.name, re.I):
            out("BLOCKED", msg="hwp·pdf만 받음: " + fpath.name)
        lock = None
        if a.submit:
            if not a.contest_id:
                out("BLOCKED", msg="--submit엔 --contest-id 필요")
            lock = JOBS / f"{a.contest_id}.submit.lock"
            try:
                os.mkdir(lock)
            except FileExistsError:
                if (lock / "SENT.txt").exists() or (JOBS / f"{a.contest_id}.submit.pressed").exists():
                    out("BLOCKED", msg="이미 보낸/누른 기록 — 접수확인으로 확인")
        c.goto(tid, f"{BASE}/receive_agree.asp?tp=contest_1"); time.sleep(3)
        c.js_json(tid, "const a=document.getElementById('agree-all');a.checked=true;a.dispatchEvent(new Event('change',{bubbles:true}));document.getElementById('writer').value=" + json.dumps(I["name"]) + ";return 1")
        ag = c.js_json(tid, "return ['agree','agree2','agree3','agree4'].every(n=>document.getElementById(n).checked)&&document.getElementById('agree5').value==='동의합니다'")
        if not ag:
            out("FAIL", msg="동의 페이지 체크 안 됨")
        c.js_json(tid, "document.querySelector('#form_board button[type=submit]').click();return 1")
        time.sleep(5)
        if not c.js_json(tid, "return !!document.getElementById('capcha')"):
            out("FAIL", msg="접수 폼으로 못 넘어감", url=c.js_json(tid, "return location.href"))
        e1, e2 = I["email"].split("@")
        V = dict(writer=I["name"], birth1=I["birth"], mobile2=I["ph"][1], mobile3=I["ph"][2], email1=e1, email2=e2,
                 subject=a.title, password1=pw, password2=pw)
        chk = c.js_json(tid, "const V=" + json.dumps(V) + ";const ph1=" + json.dumps(I["ph"][0]) + ";const sv=" + json.dumps("survey_" + str("ABCDEFGH".index(a.survey) + 1)) + r""";
const set=(el,v)=>{el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));};
document.getElementById(sv).checked=true;
const t=document.getElementById('tp1');t.checked=true;t.dispatchEvent(new Event('change',{bubbles:true}));
set(document.getElementById('mobile1'),ph1);
for(const k in V)set(document.getElementById(k),V[k]);
const cap=document.getElementById('capcha');const m=cap.closest('tr').innerText.match(/(^|\s)(\d{4,6})(\s|$)/);
if(m)set(cap,m[2]);
const o={};for(const k in V)o[k]=document.getElementById(k).value===V[k];o.mobile1=document.getElementById('mobile1').value===ph1;
o.tp1=t.checked;o.survey=document.getElementById(sv).checked;o.capcha=!!m;o.consentDisabled=document.getElementById('filename2').disabled;return o;""")
        if not all(chk.values()):
            out("FAIL", fields=chk, msg="칸 값이 안 들어감")
        up = c.upload_file(tid, str(fpath), selector="#filename")
        if not up.startswith("ok"):
            out("FAIL", msg="파일 칸 없음 " + up)
        c.js_json(tid, "const f=document.getElementById('filename');document.querySelector('.upload-name1').value=f.files[0]?f.files[0].name:'';return 1")
        fname = c.js_json(tid, "const f=document.getElementById('filename').files[0];return f?[f.name,f.size]:null")
        if not fname or fname[1] != fpath.stat().st_size:
            out("FAIL", file=fname, msg="파일 크기 다름")
        shot = None
        if a.shot_dir:
            Path(a.shot_dir).mkdir(parents=True, exist_ok=True)
            mask_vals = [I["email"], e1, I["birth"], I["ph"][1], I["ph"][2]]
            c.js_json(tid, "window.__keep=[...document.querySelectorAll('#form_board input')].map(i=>[i,i.value]);return 1")
            mask(tid, I)
            shot = []
            for i, sel in enumerate(["#tp1", "#subject", "#filename"]):
                c.js_json(tid, "document.querySelector(" + json.dumps(sel) + ").scrollIntoView({block:'center'});return 1"); time.sleep(0.5)
                p = str(Path(a.shot_dir) / f"form-before-submit-{i + 1}.png"); c.shot(tid, p); shot.append(p)
            c.js_json(tid, "window.__keep.forEach(([i,v])=>{if(i.type!=='file')i.value=v});return 1")
            again = c.js_json(tid, "const V=" + json.dumps(V) + ";return Object.keys(V).every(k=>document.getElementById(k).value===V[k])")
            if not again:
                out("FAIL", msg="캡처용 가림 뒤 값 복원 실패")
        if not a.submit:
            out("READY", fields=chk, file=fname, shot=shot, msg="dry-run — 값·파일 들어감")
        (JOBS / f"{a.contest_id}.submit.pressed").touch()
        main_js(tid, r"""(function(){const d=document.documentElement;d.dataset.al='';window.alert=m=>{d.dataset.al+=String(m)+'||'};
$(document).ajaxComplete(function(e,x){d.dataset.resp=(x.responseText||'').trim().slice(0,300);d.dataset.st=x.status+''});
$('#form_board').trigger('submit');})();""")
        r = None
        for _ in range(150):
            time.sleep(2)
            try:
                r = c.js_json(tid, "const d=document.documentElement.dataset;return {url:location.href,resp:d.resp||null,al:d.al||'',st:d.st||''}")
            except Exception:
                r = None
            if r and (r.get("resp") is not None or "confirm.asp" in (r.get("url") or "")):
                break
        at = time.strftime("%Y-%m-%dT%H:%M:%S+09:00")
        resp = (r or {}).get("resp")
        if lock:
            (lock / "SENT.txt").write_text(f"{at} resp={resp} url={(r or {}).get('url')}\n")
        if resp not in ("ok", None) and "confirm.asp" not in ((r or {}).get("url") or ""):
            out("FAIL" if resp != "duo" else "ALREADY_SUBMITTED", resp=resp, alerts=(r or {}).get("al"), at=at, msg="접수 응답이 ok 아님 — 다시 누르기 전에 접수확인")
        time.sleep(3)
        cf = confirm(tid, I, pw, a.shot_dir, fsha)
        st = "SUBMITTED" if (a.title[:15] in cf["text"] or (cf.get("server_sha256") == fsha)) else "UNCONFIRMED"
        out(st, resp=resp, at=at, submit_alerts=(r or {}).get("al"), confirm=cf, file=fname, local_sha256=fsha,
            msg="접수확인 화면에서 제목 확인" if st == "SUBMITTED" else "접수확인에서 못 찾음 — 다시 내지 말고 사람이 확인")
    finally:
        if not a.keep_tab:
            try:
                c.close_tab(tid)
            except Exception:
                pass


if __name__ == "__main__":
    main()
