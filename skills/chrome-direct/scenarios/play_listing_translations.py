#!/usr/bin/env python3
"""[저장] Play Console 기본 스토어 등록정보에 번역(언어 추가 + 이름·간단한 설명·자세한 설명) 넣기 (LLM 없이).

  play_listing_translations.py <app_id> <i18n_dir> [--dev 8396615316670096970] [--profile "Profile 1"]
        [--map en-US=en,ja-JP=ja,zh-TW=zh-Hant,es-419=es,pt-BR=pt-BR,id=id]

i18n_dir/<파일>.json 의 name/short/full 을 쓴다. 언어 관리에서 없는 언어만 추가 → 언어마다 3칸 채움(이미 같으면 SKIP) → 임시보관함에 저장 → 다음 → 저장.
그래픽·스크린샷은 건드리지 않는다(기본 언어 공용). 절대 '검토를 위해 변경사항 제출'은 누르지 않는다. 마지막 줄 RESULT: OK|FAIL.
Ghostty 안에서 실행(Chrome AppleScript -1743 방지). 마우스 실클릭 없음(MouseEvent만).
"""
import sys, os, time, json, argparse
sys.path.insert(0, os.path.expanduser("~/.claude/skills/chrome-direct"))
import chromectl as c

ap = argparse.ArgumentParser()
ap.add_argument("app_id"); ap.add_argument("i18n_dir")
ap.add_argument("--dev", default="8396615316670096970")
ap.add_argument("--profile", default="Profile 1")
ap.add_argument("--map", default="en-US=en,ja-JP=ja,zh-TW=zh-Hant,es-419=es,pt-BR=pt-BR,id=id")
a = ap.parse_args()
langs = [p.split("=") for p in a.map.split(",")]
data = {code: json.load(open(os.path.join(a.i18n_dir, f + ".json"), encoding="utf-8")) for code, f in langs}
LIM = (30, 80, 4000)

CK = "const ck=e=>['pointerdown','mousedown','pointerup','mouseup','click'].forEach(k=>e.dispatchEvent(new MouseEvent(k,{bubbles:true,cancelable:true,view:window})));"
SETV = "const setv=(el,v)=>{const p=Object.getOwnPropertyDescriptor(el.tagName=='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype,'value');el.focus();p.set.call(el,v);for(const n of ['input','change','blur'])el.dispatchEvent(new Event(n,{bubbles:true}));};"
FIELDS = "const F=()=>[...document.querySelectorAll('input,textarea')].filter(e=>e.type!='file'&&e.offsetParent).slice(0,3);"
URL = f"https://play.google.com/console/u/0/developers/{a.dev}/app/{a.app_id}/store-listings/default/edit"
t = c.new_tab(URL, profile=a.profile)
def J(js, wait=0):
    r = c.js_json(t, CK + SETV + FIELDS + js)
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
def open_menu():
    J("ck([...document.querySelectorAll('button')].find(x=>x.innerText.includes('– ')&&x.innerText.includes('arrow_drop_down')));return 1", 2)
def menu_items():
    return json.loads(J("return JSON.stringify([...document.querySelectorAll('material-select-item')].map(x=>x.getAttribute('aria-label')||x.innerText))") or "[]")
def close_menu():
    J("document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',keyCode:27,bubbles:true}));return 1", 1)
result = "FAIL"; truncated = []
try:
    if not until("return [...document.querySelectorAll('button')].some(x=>x.innerText.includes('기본값 –'))?'1':''", 40):
        raise SystemExit("RESULT: FAIL (편집 화면 안 열림)")
    open_menu(); items = menu_items(); print("메뉴:", items)
    missing = [code for code, _ in langs if not any(("– " + code) in i for i in items)]
    if missing:
        J("ck(document.querySelector('material-select-item[aria-label=\"언어 관리\"]'));return 1", 4)
        for code in missing:
            print("체크", code, J("const x=[...document.querySelectorAll('material-checkbox')].find(x=>x.offsetParent&&x.innerText.trim().endsWith('– %s'));if(!x)return 'none';if(x.getAttribute('aria-checked')!='true')ck(x);return 'ok'" % code)); time.sleep(0.6)
        print("적용:", J("const b=[...document.querySelectorAll('button')].find(x=>x.offsetParent&&x.innerText.trim()=='적용');if(!b)return 'nobtn';ck(b);return 'ok'", 5))
    else:
        close_menu()
    for code, _ in langs:
        d = data[code]; vals = [d["name"], d["short"], d["full"]]
        for i, (v, lim) in enumerate(zip(vals, LIM)):
            if len(v) > lim: truncated.append((code, i)); vals[i] = v[:lim]
        open_menu()
        r = J("const m=[...document.querySelectorAll('material-select-item')].find(x=>(x.getAttribute('aria-label')||x.innerText).includes('– %s'));if(!m)return 'nomenu';ck(m);return 'ok'" % code, 4)
        if r != "ok": print(code, "메뉴 항목 없음"); continue
        until("return F().length==3?'1':''", 15)
        cur = json.loads(J("return JSON.stringify(F().map(e=>e.value))"))
        if cur == vals:
            print(code, "SKIP(이미 같음)"); continue
        J("const v=%s;F().forEach((e,i)=>setv(e,v[i]));return 1" % json.dumps(vals), 2)
        cur = json.loads(J("return JSON.stringify(F().map(e=>e.value))"))
        print(code, "입력", [len(x) for x in cur], "일치" if cur == vals else "불일치")
        print(code, "저장:", J("const b=[...document.querySelectorAll('button')].find(x=>x.offsetParent&&x.innerText.trim()=='임시보관함에 저장');if(!b)return 'nosave';ck(b);return 'clicked'", 6))
    J("ck([...document.querySelectorAll('button')].find(x=>x.offsetParent&&x.innerText.trim()=='다음'));return 1", 6)
    print("게시 개요 저장:", J("const b=[...document.querySelectorAll('button')].find(x=>x.offsetParent&&x.innerText.trim()==='저장');if(!b)return 'nosave';ck(b);return 'clicked'", 8))
    msg = J("return document.body.innerText.includes('변경사항이 저장되었습니다')?'saved':'unknown'")
    print("저장 결과:", msg, "잘림:", truncated)
    result = "OK" if msg == "saved" else "FAIL"
finally:
    try: c.close_tab(t)
    except Exception: pass
print("RESULT:", result)
