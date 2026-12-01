"""대국민 경륜·경정 건전화 공모전(www.kracecontest.co.kr) 작품 접수 — 비회원 폼(로그인 없음). 업체 ㈜인투인미디어(사랑의열매 chest-contest와 같은 틀).

python3 krace_contest_submit.py --info ~/Documents/oguri-works/개인정보.md --pw-env KRACE_CONTEST_PW_KR --zip 02486 \
    --form <작품 폴더>/form.md [--file 작품.jpg|mp4] --field poster|shortform|slogan --shot-dir d [--profile "Profile 1"] \
    [--submit --contest-id krace-healthy-2026 --entry 1]
python3 krace_contest_submit.py confirm --info ... --pw-env ... --shot-dir d      # 접수확인만

순서(2026-11-18 krace-healthy-2026 강래민 5점):
1. receive_agree.asp?tp=contest_1: 라디오 agree·agree2 동의 + agree5 '동의합니다' + 성명(writer) → 접수하기
2. receive.asp: 참여 경로(survey_1~8, 기본 B=포털사이트검색) · 참가분야 tp1 숏폼/tp2 포스터/tp3 슬로건 · 접수자 수 개인(team_tp=1) ·
   생년월일(birth1 readonly) · 휴대폰 mobile1~3 · 이메일 email1/2 · 우편번호 zip(readonly, 카카오 우편번호 팝업 대신 값 직접) · address/address2 ·
   작품명 subject · 제작의도 description(500자) · AI 활용 type(활용함) + description2(범위) · 비밀번호 4자리 · 자동등록 방지(화면 숫자) ·
   작품 파일 #filename(슬로건 contest_3은 파일 없음)
3. --submit은 jQuery submit → receiveOk.asp 'ok'면 confirm.asp로 ('duo'=중복, '1Il1lIl'=캡차, 'end'=마감)
4. confirm.asp 성명·휴대폰·비밀번호 → 목록 캡처(개인정보 가림)
form.md는 '## 작품명' · '## 제작의도 및 작품설명' · '## AI 활용 범위' 머리 아래 문단을 그대로 쓴다.
같은 카드에 여러 작품이면 카드 잠금 폴더 안 entry별 SENT-<n>.txt로 한 작품 한 번만.
"""
import argparse, hashlib, json, os, re, secrets, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chromectl as c  # noqa: E402

BASE = "https://www.kracecontest.co.kr"
ENV = Path.home() / ".claude/.env"
JOBS = Path("/Users/ram/programming/vibecoding/공모전/_radar/jobs")
FIELD = {"shortform": "tp1", "poster": "tp2", "slogan": "tp3"}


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
    addr = re.sub(r"\s*\([^)]*\)", "", g("거주지")).strip()
    m = re.match(r"(.+?(?:로|길)\s*\d+(?:-\d+)?)\s*,?\s*(.*)$", addr)
    a1, a2 = (m.group(1), m.group(2)) if m else (addr, "")
    return dict(name=re.match(r"[가-힣]{2,4}", g("이름")).group(0),
                birth=re.search(r"\d{4}-\d{2}-\d{2}", g("생년월일")).group(0), ph=ph,
                email=re.search(r"[\w.+-]+@[\w.-]+\w", g("이메일")).group(0), addr1=a1, addr2=a2)


def form_md(p):
    t = Path(p).read_text()
    def sec(h):
        m = re.search(r"^## " + h + r"[^\n]*\n+(.*?)(?=\n## |\Z)", t, re.S | re.M)
        return re.sub(r"\s*\n\s*", " ", m.group(1)).strip() if m else ""
    return dict(title=sec("작품명"), desc=sec("제작의도 및 작품설명"), scope=sec("AI 활용 범위"), used=sec("생성형 AI 활용 여부"))


def main_js(tid, code):
    c.js_json(tid, "const s=document.createElement('script');s.textContent=" + json.dumps(code) + ";document.head.appendChild(s);return 1")


MASK = r"""(function(V){const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
while(n=w.nextNode()){let t=n.nodeValue;for(const v of V){if(v&&t.includes(v))t=t.split(v).join('●'.repeat(Math.min(v.length,6)))}n.nodeValue=t}
document.querySelectorAll('input,textarea').forEach(i=>{if(i.type!=='file'&&V.some(v=>v&&i.value.includes(v)))i.value='●●●●'})})"""


def mask(tid, I):
    vals = [I["email"], I["email"].split("@")[0], I["birth"], "-".join(I["ph"]), "".join(I["ph"]), I["ph"][1], I["ph"][2], I["addr1"], I["addr2"]]
    c.js_json(tid, MASK + "(" + json.dumps([v for v in vals if v]) + ");return 1")


def confirm(tid, I, pw, shot_dir, tag="confirm"):
    c.goto(tid, f"{BASE}/confirm.asp"); time.sleep(3)
    fm = c.js_json(tid, "const f=document.forms['form_login']||document.querySelector('form');return f?[...f.elements].map(e=>e.name+':'+e.type):null")
    c.js_json(tid, r"""const f=document.forms['form_login']||document.querySelector('form');const S=(n,v)=>{const e=f.elements[n];if(e)e.value=v};
S('name',""" + json.dumps(I["name"]) + ");S('writer'," + json.dumps(I["name"]) + ");S('mobile'," + json.dumps("".join(I["ph"]))
              + ");S('password'," + json.dumps(pw) + ");return 1")
    main_js(tid, "window.alert=m=>{document.documentElement.dataset.al=(document.documentElement.dataset.al||'')+m+'||'};const f=document.forms['form_login']||document.querySelector('form');if(typeof sendConfirm==='function'){if(sendConfirm())f.submit();}else f.submit();")
    time.sleep(5)
    r = c.js_json(tid, r"""const m=document.querySelector('.content_box01')||document.body;return {url:location.href,al:document.documentElement.dataset.al||'',
text:m.innerText.replace(/\s+/g,' ').slice(0,4000)}""") or {}
    mask(tid, I)
    shot = None
    if shot_dir:
        Path(shot_dir).mkdir(parents=True, exist_ok=True)
        shot = str(Path(shot_dir) / f"{tag}.png"); c.shot(tid, shot)
    t = r.get("text", "")
    for v in [I["email"], "".join(I["ph"]), I["ph"][1] + I["ph"][2], I["birth"]]:
        t = t.replace(v, "●●●●")
    return dict(url=r.get("url"), alerts=r.get("al"), text=t, form=fm, shot=shot)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", default="entry", choices=["entry", "confirm"])
    ap.add_argument("--info", required=True); ap.add_argument("--pw-env", required=True)
    ap.add_argument("--form"); ap.add_argument("--file"); ap.add_argument("--field", choices=list(FIELD))
    ap.add_argument("--zip"); ap.add_argument("--survey", default="B")
    ap.add_argument("--shot-dir"); ap.add_argument("--profile", default="Profile 1")
    ap.add_argument("--submit", action="store_true"); ap.add_argument("--contest-id"); ap.add_argument("--entry")
    ap.add_argument("--keep-tab", action="store_true")
    a = ap.parse_args()
    I = info(a.info); pw = pw_get(a.pw_env)
    tid = c.new_tab(f"{BASE}/receive_intro.asp?tp=contest_1", a.profile)
    try:
        time.sleep(3)
        if a.mode == "confirm":
            r = confirm(tid, I, pw, a.shot_dir)
            # 목록의 작품마다 수정(상세) 화면 → filedownload 첨부 SHA256 + 상세 캡처(개인정보 가림)
            links = c.js_json(tid, r"""return [...document.querySelectorAll('a')].map(a=>({t:a.innerText.trim(),h:a.getAttribute('href')||''})).filter(a=>/confirm_edit|edit\.asp|view/i.test(a.h)&&a.t)""") or []
            items = []
            for i, L in enumerate(links):
                c.goto(tid, BASE + "/" + L["h"].lstrip("/")); time.sleep(4)
                d = c.js_json(tid, r"""const v=id=>{const e=document.getElementById(id);return e?e.value:null};
return {title:v('subject'),desc_len:(v('description')||'').trim().length,ai:(document.querySelector("input[name='type']:checked")||{}).value||null,scope:v('description2'),
tp:(document.querySelector("input[name='tp']:checked")||{}).value||null,
files:[...document.querySelectorAll('a')].map(a=>({t:a.innerText.trim(),h:a.getAttribute('href')||''})).filter(a=>/download/i.test(a.h))}""") or {}
                hs = []
                for f in d.get("files", []):
                    c.js_json(tid, r"""const D=document.documentElement;delete D.dataset.h;delete D.dataset.n;fetch(""" + json.dumps(f["h"]) + r""",{credentials:'same-origin'}).then(r=>r.arrayBuffer()).then(b=>{D.dataset.n=b.byteLength;return crypto.subtle.digest('SHA-256',b)}).then(h=>{D.dataset.h=[...new Uint8Array(h)].map(x=>x.toString(16).padStart(2,'0')).join('')}).catch(e=>D.dataset.h='ERR');return 1""")
                    h = None
                    for _ in range(120):
                        h = c.js_json(tid, "return document.documentElement.dataset.h||null")
                        if h:
                            break
                        time.sleep(1)
                    hs.append(dict(name=f["t"], url=f["h"], sha256=h, bytes=c.js_json(tid, "return +document.documentElement.dataset.n||null")))
                d["server_files"] = hs; d["link"] = L["h"]; d.pop("files", None)
                mask(tid, I)
                if a.shot_dir:
                    p = str(Path(a.shot_dir) / f"detail-{i + 1}.png"); c.shot(tid, p); d["shot"] = p
                items.append(d)
            r["items"] = items
            out("FOUND", **r)
        F = form_md(a.form)
        if not (F["title"] and F["desc"]) or len(F["desc"]) > 500:
            out("BLOCKED", msg=f"form.md 칸 이상: 제목={bool(F['title'])} 설명길이={len(F['desc'])}")
        used = "활용함" if "활용함" in F["used"] else "활용하지 않음"
        if used == "활용함" and not F["scope"]:
            out("BLOCKED", msg="AI 활용 범위 비었음")
        fpath = fsha = None
        if a.field != "slogan":
            fpath = Path(a.file).resolve(); fsha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        lock = sent = None
        if a.submit:
            if not (a.contest_id and a.entry):
                out("BLOCKED", msg="--submit엔 --contest-id·--entry 필요")
            lock = JOBS / f"{a.contest_id}.submit.lock"
            if not lock.is_dir():
                out("BLOCKED", msg="카드 잠금 폴더가 없음 — 먼저 mkdir로 잠근다")
            sent = lock / f"SENT-{a.entry}.txt"
            if sent.exists() or (lock / f"PRESSED-{a.entry}").exists():
                out("BLOCKED", msg=f"entry {a.entry} 이미 보낸/누른 기록 — 접수확인으로 확인")
        c.goto(tid, f"{BASE}/receive_agree.asp?tp=contest_1"); time.sleep(3)
        c.js_json(tid, r"""const C=id=>{const e=document.getElementById(id);if(e){e.checked=true;e.dispatchEvent(new Event('change',{bubbles:true}));e.dispatchEvent(new Event('click',{bubbles:true}))}};
C('agree');C('agree2');const a5=document.getElementById('agree5');a5.value='동의합니다';a5.dispatchEvent(new Event('input',{bubbles:true}));
const w=document.getElementById('writer');w.value=""" + json.dumps(I["name"]) + ";w.dispatchEvent(new Event('input',{bubbles:true}));return 1")
        ag = c.js_json(tid, "return ['agree','agree2'].every(n=>document.getElementById(n).checked)&&document.getElementById('agree5').value==='동의합니다'")
        if not ag:
            out("FAIL", msg="동의 페이지 체크 안 됨")
        main_js(tid, "window.alert=m=>{document.documentElement.dataset.al=(document.documentElement.dataset.al||'')+m+'||'};document.querySelector('#form_board button[type=submit]').click();")
        time.sleep(5)
        if not c.js_json(tid, "return !!document.getElementById('capcha')"):
            out("FAIL", msg="접수 폼으로 못 넘어감", url=c.js_json(tid, "return location.href"), al=c.js_json(tid, "return document.documentElement.dataset.al||''"))
        e1, e2 = I["email"].split("@")
        V = dict(birth1=I["birth"], mobile2=I["ph"][1], mobile3=I["ph"][2], email1=e1, email2=e2, zip=a.zip,
                 address=I["addr1"], address2=I["addr2"], subject=F["title"], description=F["desc"], password1=pw, password2=pw)
        if used == "활용함":
            V["description2"] = F["scope"]
        chk = c.js_json(tid, "const V=" + json.dumps(V) + ";const ph1=" + json.dumps(I["ph"][0]) + ";const sv=" + json.dumps("survey_" + str("ABCDEFGH".index(a.survey) + 1))
                        + ";const tpid=" + json.dumps(FIELD[a.field]) + ";const used=" + json.dumps(used) + ";const nm=" + json.dumps(I["name"]) + r""";
const set=(el,v)=>{el.removeAttribute('readonly');el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));if(['birth1','zip','writer'].includes(el.id))el.setAttribute('readonly','');};
document.getElementById(sv).checked=true;
const t=document.getElementById(tpid);t.checked=true;t.dispatchEvent(new Event('change',{bubbles:true}));t.dispatchEvent(new Event('click',{bubbles:true}));
const tt=document.getElementById('team_tp');tt.checked=true;tt.dispatchEvent(new Event('click',{bubbles:true}));
set(document.getElementById('mobile1'),ph1);
for(const k in V)set(document.getElementById(k),V[k]);
[...document.querySelectorAll("input[name='type']")].forEach(r=>{if(r.value===used){r.checked=true;r.dispatchEvent(new Event('click',{bubbles:true}))}});
const cap=document.getElementById('capcha');const m=cap.closest('td').innerText.match(/(^|\s)(\d{4,6})(\s|$)/);
if(m)set(cap,m[2]);
const o={};for(const k in V)o[k]=document.getElementById(k).value===V[k];o.mobile1=document.getElementById('mobile1').value===ph1;
o.writer=document.getElementById('writer').value===nm;o.tp=t.checked;o.team=tt.checked;o.survey=document.getElementById(sv).checked;o.capcha=!!m;
o.type=(document.querySelector("input[name='type']:checked")||{}).value===used;return o;""")
        if not chk or not all(chk.values()):
            out("FAIL", fields=chk, msg="칸 값이 안 들어감")
        fname = None
        if fpath:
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
            c.js_json(tid, "window.__keep=[...document.querySelectorAll('#form_board input,#form_board textarea')].filter(i=>i.type!=='file'&&i.type!=='radio'&&i.type!=='checkbox').map(i=>[i,i.value]);return 1")
            mask(tid, I)
            shot = []
            for i, sel in enumerate(["#tp1", "#subject", "#description2", "#filename"]):
                c.js_json(tid, "document.querySelector(" + json.dumps(sel) + ").scrollIntoView({block:'center'});return 1"); time.sleep(0.5)
                p = str(Path(a.shot_dir) / f"form-{a.entry or a.field}-{i + 1}.png"); c.shot(tid, p); shot.append(p)
            c.js_json(tid, "window.__keep.forEach(([i,v])=>{i.value=v});return 1")
            again = c.js_json(tid, "const V=" + json.dumps(V) + ";return Object.keys(V).every(k=>document.getElementById(k).value===V[k])")
            if not again:
                out("FAIL", msg="캡처용 가림 뒤 값 복원 실패")
        if not a.submit:
            out("READY", fields=chk, file=fname, title=F["title"], desc_len=len(F["desc"]), shot=shot, msg="dry-run — 값·파일 들어감")
        (lock / f"PRESSED-{a.entry}").touch()
        main_js(tid, r"""(function(){const d=document.documentElement;d.dataset.al='';window.alert=m=>{d.dataset.al+=String(m)+'||'};
$(document).ajaxComplete(function(e,x){d.dataset.resp=(x.responseText||'').trim().slice(0,300);d.dataset.st=x.status+''});
$('#form_board').trigger('submit');})();""")
        r = None
        for _ in range(200):
            time.sleep(2)
            try:
                r = c.js_json(tid, "const d=document.documentElement.dataset;return {url:location.href,resp:d.resp||null,al:d.al||'',st:d.st||''}")
            except Exception:
                r = None
            if r and (r.get("resp") is not None or "confirm.asp" in (r.get("url") or "")):
                break
        at = time.strftime("%Y-%m-%dT%H:%M:%S+09:00")
        resp = (r or {}).get("resp")
        sent.write_text(f"{at} entry={a.entry} title={F['title']} resp={resp} url={(r or {}).get('url')} sha256={fsha}\n")
        if resp not in ("ok", None) and "confirm.asp" not in ((r or {}).get("url") or ""):
            out("FAIL" if resp != "duo" else "ALREADY_SUBMITTED", resp=resp, alerts=(r or {}).get("al"), at=at, msg="접수 응답이 ok 아님 — 다시 누르기 전에 접수확인")
        time.sleep(3)
        cf = confirm(tid, I, pw, a.shot_dir, tag=f"confirm-{a.entry}")
        st = "SUBMITTED" if F["title"][:12] in cf["text"] else "UNCONFIRMED"
        out(st, resp=resp, at=at, submit_alerts=(r or {}).get("al"), confirm=cf, file=fname, local_sha256=fsha, title=F["title"],
            msg="접수확인 화면에서 제목 확인" if st == "SUBMITTED" else "접수확인에서 못 찾음 — 다시 내지 말고 사람이 확인")
    finally:
        if not a.keep_tab:
            try:
                c.close_tab(tid)
            except Exception:
                pass


if __name__ == "__main__":
    main()
