#!/usr/bin/env python3
# CLAUDE_P_MAX=0
"""[저장] Play Console 기본 스토어 등록정보의 소개글·그림을 로컬 폴더 내용으로 통째로 교체 (LLM 없이).

  play_listing_update.py <app_id> <폴더> [--dev ...] [--profile "Profile 1"] [--tag drape] [--save]

폴더 구조(fastlane과 같음): title.txt short_description.txt full_description.txt
                          images/icon.png images/featureGraphic.png images/phoneScreenshots/1.png ...
옛 그림은 칸에서 빼고(라이브러리에는 남음) 새 그림을 '<tag>-<이름>'으로 올려 넣는다.
--save 없으면 화면만 채우고 저장하지 않는다. --save면 '임시보관함에 저장' → '다음' → '저장'(게시 개요에 담김)까지.
절대 안 하는 것: '검토를 위해 변경사항 제출'. 마지막 줄에 RESULT: OK|DRY|FAIL.
"""
import sys, os, time, json, argparse, glob, shutil, tempfile
sys.path.insert(0, os.path.expanduser("~/.claude/skills/chrome-direct"))
import chromectl as c
ap = argparse.ArgumentParser()
ap.add_argument("app_id"); ap.add_argument("dir"); ap.add_argument("--dev", default="8396615316670096970")
ap.add_argument("--profile", default="Profile 1"); ap.add_argument("--tag", default="new"); ap.add_argument("--save", action="store_true")
ap.add_argument("--shots", default=tempfile.gettempdir(), help="확인 화면을 남길 폴더")
a = ap.parse_args()
rd = lambda n: open(os.path.join(a.dir, n), encoding="utf-8").read().strip()
TXT = [rd("title.txt"), rd("short_description.txt"), rd("full_description.txt")]
for s, m in zip(TXT, (30, 80, 4000)):
    if not s or len(s) > m: sys.exit("RESULT: FAIL 글자 수 %d/%d" % (len(s), m))
tmp = tempfile.mkdtemp()
def cp(p, n):
    q = os.path.join(tmp, a.tag + "-" + n + os.path.splitext(p)[1]); shutil.copy(p, q); return q
im = os.path.join(a.dir, "images")
GROUPS = [("앱 아이콘", [cp(im + "/icon.png", "icon")]), ("그래픽 이미지", [cp(im + "/featureGraphic.png", "feature")]),
          ("휴대전화 스크린샷", [cp(p, "shot" + os.path.basename(p)[:-4]) for p in sorted(glob.glob(im + "/phoneScreenshots/*.png"))[:8]])]
PRE = ("const V=e=>e&&e.getClientRects().length>0;const T=e=>(e.innerText||'').replace(/\\s+/g,' ').trim();"
       "const CK=e=>['pointerdown','mousedown','pointerup','mouseup','click'].forEach(k=>e.dispatchEvent(new MouseEvent(k,{bubbles:true,cancelable:true,view:window})));"
       "const EN=e=>{e.focus();['keydown','keypress','keyup'].forEach(k=>e.dispatchEvent(new KeyboardEvent(k,{key:'Enter',code:'Enter',keyCode:13,which:13,bubbles:true,cancelable:true})))};"
       # 칸: 제목 글자를 가진 가장 작은 덩어리 중 '애셋 라이브러리/추가' 버튼을 품은 것
       "const SEC=n=>{const h=[...document.querySelectorAll('h1,h2,h3,h4,h5,label,div,span')].filter(V).filter(e=>T(e).replace(/ ?\\*$/,'')==n).pop();let p=h;while(p&&![...p.querySelectorAll('button')].some(b=>/애셋 라이브러리 열기|애셋 추가/.test(T(b))))p=p.parentElement;return p};")
t = c.new_tab("https://play.google.com/console/u/0/developers/%s/app/%s/store-listings/default/edit" % (a.dev, a.app_id), a.profile)
png = os.path.join(a.shots, "listing.png")
def shot(m, p):  # 다른 세션이 탭을 여닫는 순간 색인이 어긋나도 멈추지 않는다
    for _ in range(3):
        try: return c.shot(m, p)
        except Exception: time.sleep(1.5)
def J(code, w=0):
    r = c.run_js(t, "(()=>{try{" + PRE + code + "}catch(e){return 'ERR '+e.message}})()", 60)
    if w: time.sleep(w)
    return r
def until(code, n=30, w=1):
    for _ in range(n):
        r = J(code)
        if r and not str(r).startswith("ERR"): return r
        shot(t, png); time.sleep(w)
    return None
BTN = "const B=s=>[...document.querySelectorAll('button')].filter(V).filter(b=>T(b)==s&&!b.disabled&&b.getAttribute('aria-disabled')!='true').pop();"
res = "FAIL"
try:
    c.front(t)
    if not until("return [...document.querySelectorAll('textarea')].some(V)?'1':''", 50): raise SystemExit("편집 화면 안 열림")
    time.sleep(3)
    for i, s in enumerate(TXT):
        J("const e=[...document.querySelectorAll('input,textarea')].filter(e=>e.type!='file'&&V(e))[%d];e.focus();e.select();document.execCommand('insertText',false,%s);e.dispatchEvent(new Event('change',{bubbles:true}));e.blur();return 1" % (i, json.dumps(s)), 1)
    got = json.loads(J("return JSON.stringify([...document.querySelectorAll('input,textarea')].filter(e=>e.type!='file'&&V(e)).slice(0,3).map(e=>e.value))"))
    print("글:", [g.strip() == s for g, s in zip(got, TXT)])
    if [g.strip() for g in got] != TXT: raise SystemExit("글이 안 맞음")
    for name, files in GROUPS:
        for _ in range(10):
            r = J("const s=SEC(%s);const b=[...s.querySelectorAll('button')].filter(V).find(b=>T(b)=='close');if(!b)return 'none';CK(b);return 'x'" % json.dumps(name), 1.5)
            if r != "x": break
        print(name, "비움:", r)
        print(" 열기:", J("const s=SEC(%s);const b=[...s.querySelectorAll('button')].filter(V).find(b=>/애셋 추가|애셋 라이브러리 열기/.test(T(b)));CK(b);return T(b)" % json.dumps(name), 4))
        shot(t, png)
        for f in files:
            n = os.path.basename(f)
            if not J("return [...document.querySelectorAll('asset-list-row')].filter(V).some(e=>T(e).includes(%s))?'1':''" % json.dumps(n)):
                k = J("const x=[...document.querySelectorAll('input[type=file]')];return x.map((e,i)=>i+':'+e.accept+':'+!!e.closest('asset-library,.cdk-overlay-pane,[role=dialog],aside')).join(' | ')")
                idx = J("const x=[...document.querySelectorAll('input[type=file]')];return String(x.length-1)")
                print("  입력칸", k, "→", c.upload_file(t, f, idx=int(idx)))
                until("return [...document.querySelectorAll('asset-list-row')].filter(V).some(e=>T(e).includes(%s))?'1':''" % json.dumps(n), 40)
            # 방금 올린 그림은 저절로 칸에 들어가고, 라이브러리에 이미 있던 그림은 타일(role=checkbox)을 눌러야 들어간다
            inn = "return T(SEC(%s)).includes(%s)?'1':''" % (json.dumps(name), json.dumps(n))
            ok1 = until(inn, 4)
            if not ok1:  # 다른 선택을 풀고 → 타일 선택 → 아래 떠 있는 '붙이기(클립)' 버튼. 옆의 휴지통은 절대 안 누른다
                J("[...document.querySelectorAll('asset-tile[aria-checked=true]')].forEach(e=>e.click());return 1", 1)
                J("const r=[...document.querySelectorAll('asset-list-row')].filter(V).find(e=>T(e).includes(%s));const g=r.querySelector('asset-tile');g.scrollIntoView({block:'center'});if(g.getAttribute('aria-checked')!='true')g.click();return 1" % json.dumps(n), 2)
                at = J("const x=[...document.querySelectorAll('button,[role=button]')].filter(V).filter(b=>/attach|add_link/.test(T(b)));if(!x.length)return 'NO '+[...document.querySelectorAll('button,[role=button]')].filter(V).map(b=>T(b)+'['+(b.getAttribute('aria-label')||'')+']').join('|').slice(0,900);x[0].click();return T(x[0])+'['+x[0].getAttribute('aria-label')+']'", 2)
                print("   붙이기:", at)
                ok1 = until(inn, 8)
            print("  ", n, "들어감" if ok1 else "안 들어감")
            if not ok1: shot(t, png); raise SystemExit("그림이 칸에 안 들어감: " + n)
        shot(t, os.path.join(a.shots, "pick_%s.png" % name.replace(" ", "")))
        J("const b=[...document.querySelectorAll('button')].filter(V).find(b=>b.getAttribute('aria-label')=='측면 패널 닫기');if(b)CK(b);return 1", 2)
    J("SEC('휴대전화 스크린샷').scrollIntoView();return 1", 2); shot(t, png)
    ok = "true" if all(J("const s=T(SEC(%s));return String(%s.every(n=>s.includes(n)))" % (json.dumps(nm), json.dumps([os.path.basename(f) for f in fs]))) == "true" for nm, fs in GROUPS) else "false"; print("그림 다 들어감:", ok)
    if ok != "true": raise SystemExit("그림이 빠짐")
    if not a.save: res = "DRY"
    else:
        print("임시 저장:", J(BTN + "const b=B('임시보관함에 저장');if(!b)return 'no';CK(b);return 'ok'", 8)); shot(t, png)
        print("다음:", J(BTN + "const b=B('다음');if(!b)return 'no';CK(b);return 'ok'", 8)); shot(t, png)
        print("저장:", J(BTN + "const b=B('저장');if(!b)return 'no';CK(b);return 'ok'", 9)); shot(t, png)
        m = J("return document.body.innerText.includes('변경사항이 저장되었습니다')?'saved':T(document.querySelector('[role=main],main')||document.body).slice(-900)"); print("결과:", m)
        res = "OK" if m == "saved" or "전송 준비 완료" in m else "FAIL"  # 저장되면 등록정보 목록으로 넘어가기도 한다
except SystemExit as e: print("멈춤:", e)
finally:
    try: c.run_js(t, "window.onbeforeunload=null;const P=BeforeUnloadEvent.prototype;P.preventDefault=function(){};Object.defineProperty(P,'returnValue',{configurable:true,get(){return ''},set(){}});1", 8); c.close_tab(t)
    except Exception: pass
print("RESULT:", res)
