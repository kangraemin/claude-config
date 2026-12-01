#!/usr/bin/env python3
"""[저장] Play Console 기본 스토어 등록정보 언어 바꾸기 (LLM 없이).

  play_listing_default_lang.py <app_id> <lang> [--dev 8396615316670096970] [--profile "Profile 1"]
        [--name 한국어] [--drop en-US] [--assets icon_512.png,feature_1024x500.png,screenshot_1.png,...]

하는 일(끝: 리뷰 단계 '저장' → 게시 개요 스토어 등록정보에 새 언어가 보임): 기본 스토어 등록정보 편집 → 언어 관리에서 <lang> 추가 → '기본값으로 설정' → <drop> 삭제 → 적용
         → 옛 기본 언어의 이름·간단한 설명·자세한 설명을 새 기본 언어 칸에 복사(비어 있을 때만)
         → 애셋 라이브러리에서 아이콘·그래픽·스크린샷 다시 선택 → '임시보관함에 저장'.
이미 <lang>이 기본이면 언어 단계는 건너뛰고(ALREADY), 비어 있는 텍스트·애셋만 채운다.
절대 안 하는 것: '검토를 위해 변경사항 제출'. 마지막 줄에 RESULT: OK|ALREADY|FAIL 을 찍는다.
주의: Chrome AppleScript는 Ghostty 안에서 돌려야 -1743이 안 난다. 마우스 실클릭 없이 MouseEvent/Enter 키 이벤트만 쓴다.
"""
import sys, os, time, json, argparse
sys.path.insert(0, os.path.expanduser("~/.claude/skills/chrome-direct"))
import chromectl as c

ap = argparse.ArgumentParser()
ap.add_argument("app_id"); ap.add_argument("lang")
ap.add_argument("--dev", default="8396615316670096970")
ap.add_argument("--profile", default="Profile 1")
ap.add_argument("--name", default="한국어", help="언어 관리 검색어(예: 한국어, 日本語 말고 콘솔 표기)")
ap.add_argument("--drop", default="en-US", help="지울 옛 기본 언어 코드(없으면 '')")
ap.add_argument("--assets", default="icon_512.png,feature_1024x500.png,screenshot_1.png,screenshot_2.png,screenshot_3.png,screenshot_4.png,screenshot_5.png")
a = ap.parse_args()

CK = "const ck=e=>['pointerdown','mousedown','pointerup','mouseup','click'].forEach(k=>e.dispatchEvent(new MouseEvent(k,{bubbles:true,cancelable:true,view:window})));"
ENTER = "const en=g=>{g.focus();for(const k of ['keydown','keyup'])g.dispatchEvent(new KeyboardEvent(k,{key:'Enter',code:'Enter',keyCode:13,which:13,bubbles:true}))};"
URL = f"https://play.google.com/console/u/0/developers/{a.dev}/app/{a.app_id}/store-listings/default/edit"
t = c.new_tab(URL, profile=a.profile)
def J(js, wait=0):
    r = c.js_json(t, CK + ENTER + js)
    if wait: time.sleep(wait)
    return r
def until(js, tries=30, gap=1.0):
    for _ in range(tries):
        try:
            r = J(js)
            if r and r not in ("0", "false", "null"): return r
        except Exception: pass
        time.sleep(gap)
    return None
SETV = "const setv=(el,v)=>{const p=Object.getOwnPropertyDescriptor(el.tagName=='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype,'value');p.set.call(el,v);for(const n of ['input','change','blur'])el.dispatchEvent(new Event(n,{bubbles:true}));};"
FIELDS = "const F=()=>[...document.querySelectorAll('input,textarea')].filter(e=>e.type!='file'&&e.offsetParent).slice(0,3);"
result = "FAIL"
try:
    ok = until("return [...document.querySelectorAll('button')].some(x=>x.innerText.includes('기본값 –'))?'1':''", 40)
    if not ok: raise SystemExit("RESULT: FAIL (편집 화면 안 열림)")
    label = J("return [...document.querySelectorAll('button')].find(x=>x.innerText.includes('기본값 –')).innerText.replace(/\\n/g,' ')")
    print("현재:", label)
    already = a.lang in (label or "")
    saved = {}
    if not already:
        saved = json.loads(J(FIELDS + "return JSON.stringify(F().map(e=>e.value))") or "[]")
        J("ck([...document.querySelectorAll('button')].find(x=>x.innerText.includes('기본값 –')));return 1", 2)
        J("ck(document.querySelector('material-select-item[aria-label=\"언어 관리\"]'));return 1", 4)
        until("return document.querySelector('.cdk-overlay-pane input')?'1':''")
        J("const i=document.querySelector('.cdk-overlay-pane input');const p=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value');i.focus();p.set.call(i,%s);i.dispatchEvent(new Event('input',{bubbles:true}));return 1" % json.dumps(a.name), 3)
        until("const x=[...document.querySelectorAll('material-checkbox')].find(x=>x.offsetParent&&x.innerText.includes('%s'));if(!x)return '';ck(x);return '1'" % a.lang)
        time.sleep(2)
        J("ck([...document.querySelectorAll('button[aria-label*=\"%s\"]')].pop());return 1" % a.lang, 3)
        print("기본값 설정:", J("const m=[...document.querySelectorAll('material-select-item,[role=menuitem]')].filter(x=>x.innerText.includes('기본값으로 설정'));if(!m.length)return 'none';ck(m[m.length-1]);return 'ok'", 3))
        if a.drop:
            J("const b=[...document.querySelectorAll('button[aria-label*=\"%s\"]')].pop();if(b)ck(b);return 1" % a.drop, 3)
            print("옛 언어 삭제:", J("const m=[...document.querySelectorAll('material-select-item,[role=menuitem]')].filter(x=>x.innerText.trim()=='삭제');if(!m.length)return 'none';ck(m[m.length-1]);return 'ok'", 3))
        J("ck([...document.querySelectorAll('button')].find(x=>x.offsetParent&&x.innerText.trim()=='적용'));return 1", 5)
        label = J("return [...document.querySelectorAll('button')].find(x=>x.innerText.includes('기본값 –')).innerText.replace(/\\n/g,' ')")
        print("변경 후:", label)
        if a.lang not in (label or ""): raise SystemExit("RESULT: FAIL (기본 언어가 안 바뀜)")
    # 텍스트: 비어 있는 칸만 복사
    if saved:
        J(FIELDS + SETV + "const v=%s;const f=F();f.forEach((e,i)=>{if(!e.value&&v[i])setv(e,v[i])});return 1" % json.dumps(saved), 1)
    # 애셋: 칸마다 '애셋 추가' → 라이브러리에서 이름으로 Enter 선택 → '추가'
    groups = [(0, [n for n in a.assets.split(",") if n.startswith("icon")]),
              (1, [n for n in a.assets.split(",") if n.startswith("feature")]),
              (2, [n for n in a.assets.split(",") if n.startswith("screenshot")])]
    for idx, names in groups:
        if not names: continue
        J("ck([...document.querySelectorAll('button')].filter(e=>e.offsetParent&&e.innerText.trim()==='애셋 추가')[%d]);return 1" % idx, 3)
        for n in names:
            r = until("const r=[...document.querySelectorAll('asset-list-row')].filter(e=>e.offsetParent&&e.innerText.includes('%s'))[0];if(!r)return '';const g=r.querySelector('[role=group]');if((g.getAttribute('aria-label')||'').startsWith('선택됨'))return 'already';en(g);return 'picked'" % n, 8)
            print(" 선택", n, r)
        print(" 추가:", J("const b=[...document.querySelectorAll('button')].find(x=>x.offsetParent&&x.innerText.trim().endsWith('추가')&&x.innerText.trim()!=='애셋 추가');if(!b)return 'nobtn';ck(b);return 'ok'", 3))
        J("const b=[...document.querySelectorAll('button')].find(x=>x.offsetParent&&x.innerText.trim()=='close');if(b)ck(b);return 1", 2)
    print("저장:", J("const b=[...document.querySelectorAll('button')].find(x=>x.offsetParent&&x.innerText.trim()=='임시보관함에 저장');if(!b)return 'nosave';ck(b);return 'clicked'", 8))
    msg = J("return document.body.innerText.includes('변경사항이 저장되었습니다')?'saved':'unknown'")
    print("임시보관함:", msg)
    # 게시 개요에 반영하려면 '다음'(리뷰) → '저장'까지 눌러야 한다. '검토를 위해 제출'은 게시 개요 화면에만 있어 여기선 안 눌린다.
    J("ck([...document.querySelectorAll('button')].find(x=>x.offsetParent&&x.innerText.trim()=='다음'));return 1", 6)
    print("게시 개요 저장:", J("const b=[...document.querySelectorAll('button')].find(x=>x.offsetParent&&x.innerText.trim()==='저장');if(!b)return 'nosave';ck(b);return 'clicked'", 8))
    msg = J("return document.body.innerText.includes('변경사항이 저장되었습니다. 게시 개요')?'saved':'unknown'")
    print("저장 결과:", msg)
    result = "ALREADY" if (already and msg == "saved") else ("OK" if msg == "saved" else "FAIL")
finally:
    try: c.close_tab(t)
    except Exception: pass
print("RESULT:", result)
