"""라우드소싱(loud.kr) 콘테스트 작품 등록 — 2026-10-21 사유정원(212937)·2026-10-23 무원(211984)에서 실제로 돈 순서.

사용:
  python3 loud_submit.py <contest_no> --images a.png b.png ... --desc-file d.txt \
      [--lang 한국어] [--color 블랙] [--style 단순한 --style 고급스러운] [--shots-dir dir] \
      [--submit --contest-id <board id>] [--list-tags] [--check]
  --desc-file: 첫 줄 = 작품 제목, 나머지 = 작품 설명.
  --check: 콘테스트 참여작 목록에서 내 작품(닉네임) 번호만 읽고 끝(제출 안 함).
  --list-tags: 태그 고르기 창 내용을 출력하고 멈춤(옵션 이름 확인용).
  --submit 없으면 세부 정보까지 채우고 '업로드' 직전에서 멈춘다(dry-run).

순서(함정 포함):
  1. 콘테스트 페이지 /contest/view/<no>/portfolio → '콘테스트 참여하기' 버튼(주소 /contest/<no>/join 으로 바로 가면
     '디자이너만 참여' alert). 로그인 = Profile 1의 라우드 이메일 계정(로그아웃이면 BLOCKED — 비번 LOUD_PASSWORD).
  2. 약관: label '약관에 전부 동의합니다.' 클릭 → '동의함'.
  3. 본문 편집기: 사이드 '이미지 추가' 타일을 누를 때마다 새 <input type=file id=inputN>이 생긴다 → 그 칸에
     DataTransfer로 파일을 넣고 change. (가운데 '이미지' 도구 클릭은 input.click()이 사용자 동작 없이 막혀 아무 일도
     안 생긴다. 처음부터 DOM에 있는 file 입력 두 개는 그리드 편집기·대표이미지용이라 본문에 안 들어간다. drop 이벤트도 무시.)
     base64는 osascript 한 번에 넘기면 느려서 30만 자씩 window 변수에 쌓은 뒤 File로 만든다.
  4. '계속' → 세부 정보: 대표이미지 '콘텐츠에서 선택' → 첫 이미지 → 완료 → '대표이미지 자르기' 완료.
     #titleInput, #descInput 은 native setter + input 이벤트. 태그는 .tag-edit .loud-tag → 창에서 언어·색·스타일을
     pointerdown~click 이벤트로 고르고 '선택완료'(그냥 click()은 안 먹음).
  5. 세부 정보 창 '업로드' → '콘테스트에 참여하시겠습니까?' → '등록하기' → '잘 등록' 문구 + 목록에 #N (닉네임).
"""
import base64, json, os, re, sys, time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as cm  # noqa: E402
from _common import c  # noqa: E402

MC = 'for(const t of ["pointerdown","mousedown","pointerup","mouseup","click"])__e.dispatchEvent(new MouseEvent(t,{bubbles:true}));'
TM = '[...document.querySelectorAll(".modal-header")].find(d=>d.innerText.includes("작품 태그 선택하기")).parentElement'
NICK_RE = r'#(\d+)\s*\(([^)\n]+)\)'


def main():
    ap = cm.parser("라우드 콘테스트 작품 등록", submit=True)
    ap.add_argument("contest_no")
    ap.add_argument("--images", nargs="*", default=[])
    ap.add_argument("--desc-file")
    ap.add_argument("--lang", default="한국어")
    ap.add_argument("--color", action="append", default=[])
    ap.add_argument("--style", action="append", default=[])
    ap.add_argument("--shots-dir")
    ap.add_argument("--list-tags", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--tab", help="이미 연 탭 id (예: id:123) — 새 탭 대신 사용")
    a = ap.parse_args()
    url = f"https://www.loud.kr/contest/view/{a.contest_no}/portfolio"
    out = {"contest": a.contest_no}

    def body():
        tid = a.tab
        if tid:
            c.goto(tid, url); time.sleep(6)
            go(tid)
        else:
            with cm.tab(url, a) as t:
                time.sleep(5)
                go(t)

    def go(T):
        J = lambda b, timeout=40: c.js_json(T, b, timeout)  # noqa: E731

        def step(k, v):
            out[k] = v
            print(">>", k, v, file=sys.stderr, flush=True)

        def clicktext(t, scope="document"):
            return J(f'const b=[...{scope}.querySelectorAll("button,a")].find(b=>b.innerText.trim()=={json.dumps(t)});if(!b)return "NF";b.click();return "ok"')

        def shot(name):
            if a.shots_dir:
                Path(a.shots_dir).mkdir(parents=True, exist_ok=True)
                c.shot(T, f"{a.shots_dir}/{name}.png")

        def setv(sel, val):
            return J(f'''const e=document.querySelector({json.dumps(sel)});const p=e.tagName=="TEXTAREA"?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;
Object.getOwnPropertyDescriptor(p,"value").set.call(e,{json.dumps(val)});e.dispatchEvent(new Event("input",{{bubbles:true}}));e.dispatchEvent(new Event("change",{{bubbles:true}}));return e.value.length''')

        def push_file(path, sel):
            data = base64.b64encode(open(path, "rb").read()).decode()
            J('window.__b="";return 1')
            for i in range(0, len(data), 300000):
                J("window.__b+=" + json.dumps(data[i:i + 300000]) + ";return window.__b.length", timeout=90)
            name = os.path.basename(path)
            mime = "image/png" if name.lower().endswith(".png") else "image/jpeg"
            return J(f'''const bin=atob(window.__b);const u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);
const f=new File([u],{json.dumps(name)},{{type:{json.dumps(mime)}}});const dt=new DataTransfer();dt.items.add(f);
const inp=document.querySelector({json.dumps(sel)});inp.files=dt.files;inp.dispatchEvent(new Event('change',{{bubbles:true}}));inp.dispatchEvent(new Event('input',{{bubbles:true}}));window.__b="";return f.size''', timeout=90)

        def scroll_mine(nums):
            # 11/28: 첫 '#N' 칸으로 스크롤하면 남의 비공개 작품만 찍힌다 → 내 작품 번호 '#N (' 카드로 스크롤
            if not nums:
                return
            J('const n=' + json.dumps(nums[-1]) + ';const e=[...document.querySelectorAll("*")].filter(x=>x.childElementCount<=2&&x.innerText&&x.innerText.trim().startsWith("#"+n+" ("));const t=e.pop();if(t){t.scrollIntoView({block:"center"});return 1}return 0'); time.sleep(2)

        def mine():
            t = J('return document.body.innerText.replace(/[\\ud800-\\udfff]/g,"")')
            nick = J('const m=document.body.innerText.match(/(\\S+?)\\.{0,3}님!/);return m?m[1]:""') or ""
            hits = [n for n, who in re.findall(NICK_RE, t) if nick and who.startswith(nick.rstrip("."))]
            return t, nick, hits

        txt = J("return document.body.innerText")
        if "로그인" in txt[:400] and "님!" not in txt:
            raise cm.Blocked("LOGIN_REQUIRED 라우드 로그아웃 — accounts.stunning.kr 이메일 로그인(LOUD_PASSWORD) 필요")
        _, nick, hits = mine()
        step("nick", nick)
        step("my_entries_before", hits)
        if a.check:
            scroll_mine(hits)
            shot("check")
            cm.emit(out, "OK", f"my entries {hits}")
            return
        if hits and a.submit:
            shot("already")
            raise cm.Blocked(f"ALREADY_ENTERED 참여작에 내 작품 #{','.join(hits)} 있음 — 다시 내지 않음")

        title, desc = open(a.desc_file).read().strip().split("\n", 1)
        step("join", J('const el=[...document.querySelectorAll("a,button")].find(e=>e.innerText.trim()=="콘테스트 참여하기");if(!el)return "NF";el.click();return "ok"'))
        time.sleep(6)
        J('const el=[...document.querySelectorAll("label")].find(e=>e.innerText.includes("약관에 전부 동의"));if(el)el.click();return 1'); time.sleep(1)
        step("terms", clicktext("동의함")); time.sleep(5)
        if "이미지 추가" not in J("return document.body.innerText"):
            raise RuntimeError("편집기 화면이 안 열림")

        n_up = 0
        for p in a.images:
            before = J('return [...document.querySelectorAll("input[type=file]")].map(x=>x.id)')
            J('const el=[...document.querySelectorAll("button,div,li,a,span")].filter(e=>e.innerText&&e.innerText.trim()=="이미지 추가").pop();el.click();return 1')
            new = None
            for _ in range(20):
                time.sleep(1)
                ids = J('return [...document.querySelectorAll("input[type=file]")].map(x=>x.id)')
                cand = [i for i in ids if i and i not in before and re.match(r"input\d+$", i)]
                if cand:
                    new = cand[-1]; break
            if not new:
                raise RuntimeError(f"'이미지 추가' 뒤 새 입력칸이 안 생김 ({p})")
            push_file(p, "#" + new)
            base = os.path.basename(p)
            for _ in range(60):
                time.sleep(2)
                k = J(f'return [...document.querySelectorAll(".editor-inner img")].filter(i=>!i.src.startsWith("data:")&&i.naturalWidth>300).length')
                if k > n_up:
                    break
            n_up = k
            step(f"img {base}", f"#{new} → 본문 {n_up}장")
        if n_up != len(a.images):
            raise RuntimeError(f"본문 이미지 {n_up}장 ≠ {len(a.images)}장")
        shot("body")

        step("continue", clicktext("계속")); time.sleep(3)
        J('const el=[...document.querySelectorAll("button,a,div,span,label")].filter(e=>e.innerText&&e.innerText.trim()=="콘텐츠에서 선택").pop();el.click();return 1'); time.sleep(2)
        P = '[...document.querySelectorAll(".modal-header")].find(d=>d.innerText.includes("콘텐츠에서 선택하기")).parentElement'
        J(f'const d={P};d.querySelector(".img-wrap img").click();return 1'); time.sleep(1)
        J(f'const d={P};[...d.querySelectorAll("button")].find(b=>b.innerText.trim()=="완료").click();return 1'); time.sleep(3)
        P2 = '[...document.querySelectorAll(".modal-header")].find(d=>d.innerText.includes("대표이미지 자르기")).parentElement'
        J(f'const d={P2};[...d.querySelectorAll("button")].find(b=>b.innerText.trim()=="완료").click();return 1'); time.sleep(4)
        step("cover", J('return [...document.querySelectorAll("img")].filter(i=>i.src.includes("/covers/")).length'))
        step("title_desc", (setv("#titleInput", title.strip()), setv("#descInput", desc.strip())))

        J('const __e=document.querySelector(".tag-edit .loud-tag");' + MC + 'return 1'); time.sleep(1.5)
        if a.list_tags:
            step("tag_modal", J(f"const d={TM};return d.innerText"))
        pick = lambda lab: J(f'const d={TM};const __e=[...d.querySelectorAll("*")].find(x=>x.childElementCount==0&&x.innerText&&x.innerText.trim()=={json.dumps(lab)});if(!__e)return "NF";' + MC + 'return "ok"')  # noqa: E731
        step("lang", pick(a.lang)); time.sleep(1)
        if a.list_tags:
            step("tag_modal2", J(f"const d={TM};return d.innerText"))
        for col in a.color:
            step(f"color {col}", J(f'const d={TM};const it=[...d.querySelectorAll(".color-list__item")].find(x=>x.innerText.trim()=={json.dumps(col)});if(!it)return "NF";const __e=it.querySelector(".color-list__colors");' + MC + 'return "ok"')); time.sleep(1)
        step("style_modal", J(f"const d={TM};return d.innerText.replace(/\\n+/g,' ')"))
        got = 0
        for w in a.style:
            r = J(f'const d={TM};const __e=[...d.querySelectorAll(".select-area *")].find(x=>x.childElementCount<=1&&x.innerText&&x.innerText.trim().endsWith({json.dumps(w)}));if(!__e)return "NF";' + MC + 'return "ok"')
            step(f"style {w}", r); got += r == "ok"; time.sleep(0.7)
        if a.style and not got:
            raise cm.Blocked(f"STYLE_NOT_FOUND {a.style} — style_modal의 이름으로 다시 실행")
        if a.list_tags:
            cm.emit(out, "LIST_TAGS", "태그 창 열린 채로 멈춤")
            return
        J(f'const d={TM};const __e=[...d.querySelectorAll("button")].find(b=>b.innerText.trim()=="선택완료");' + MC + 'return "ok"'); time.sleep(1.5)
        step("tags", J('return document.querySelector(".tag-edit").innerText'))
        shot("before")
        if not a.submit:
            cm.emit(out, "DRY_RUN", "세부 정보까지 채움, 업로드 안 누름")
            return

        lock = cm.guard_and_lock(a.contest_id) if a.contest_id and not (cm.JOBS / f"{a.contest_id}.submit.lock").exists() else None
        if a.contest_id and not lock:
            ev = cm.submitted_evidence(a.contest_id)
            if ev:
                raise cm.Blocked("ALREADY_SUBMITTED " + " / ".join(ev))
            step("lock", "지휘 세션이 잡은 잠금 사용")
        M = '[...document.querySelectorAll(".modal-header")].find(d=>d.innerText.includes("세부 정보 설정")).parentElement'
        step("upload", J(f'const d={M};const b=[...d.querySelectorAll(".action button")].find(b=>b.innerText.trim()=="업로드");if(!b)return "NF";b.click();return "ok"')); time.sleep(6)
        step("confirm_dialog", J('return document.body.innerText.includes("콘테스트에 참여하시겠습니까?")'))
        step("register", clicktext("등록하기"))
        step("pressed_at", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        ok = False
        for _ in range(15):
            time.sleep(3)
            t = J('return document.body.innerText.replace(/[\\ud800-\\udfff]/g,"")')
            if "잘 등록" in t:
                ok = True; break
        shot("after")
        clicktext("확인"); time.sleep(3)
        _, _, hits2 = mine()
        step("my_entries_after", hits2)
        scroll_mine(sorted(set(hits2) - set(hits)) or hits2)
        shot("entries")
        if ok or (set(hits2) - set(hits)):
            cm.emit(out, "SUBMITTED", f"#{','.join(sorted(set(hits2) - set(hits)))}")
        else:
            cm.mark_not_sent(lock, "등록 확인 안 됨")
            out["note"] = "등록하기 누름, 완료 문구 못 봄 — 다시 누르지 말고 --check로 확인"
            cm.emit(out, "UNCONFIRMED")
            sys.exit(2)

    cm.run(body, a, f"라우드 콘테스트 {a.contest_no} 작품 등록(이미지 {len(a.images)}장, 설명 {a.desc_file}). 이미 내 작품이 있으면 등록하지 말 것.")


if __name__ == "__main__":
    main()
