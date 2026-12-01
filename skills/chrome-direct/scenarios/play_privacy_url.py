#!/usr/bin/env python3
"""[저장] Play Console '앱 콘텐츠 > 개인정보처리방침' URL 바꾸기 (LLM 없이).

  play_privacy_url.py <app_id> <url> [--dev 8396615316670096970] [--profile "Profile 1"] [--submit]

--submit 없으면 지금 값만 보여 준다(dry-run). --submit이면 칸을 바꾸고 '저장'을 누른 뒤 다시 열어 값이 바뀌었는지 확인한다.
이 화면의 저장은 바로 반영되고 '검토를 위해 변경사항 제출'은 필요 없다(앱 콘텐츠 항목).
마지막 줄: RESULT: OK|ALREADY|DRY|FAIL
처음 씀: 2026-11-10 먹맵(4975728941583621506) → https://mukmap.kr/privacy/app?from=play (스토어 앱엔 토스 문구 금지)
"""
import sys, os, time, json, argparse
sys.path.insert(0, os.path.expanduser("~/.claude/skills/chrome-direct"))
import chromectl as c

ap = argparse.ArgumentParser()
ap.add_argument("app_id"); ap.add_argument("url")
ap.add_argument("--dev", default="8396615316670096970")
ap.add_argument("--profile", default="Profile 1")
ap.add_argument("--submit", action="store_true")
a = ap.parse_args()

PAGE = f"https://play.google.com/console/u/0/developers/{a.dev}/app/{a.app_id}/app-content/privacy-policy"
CK = "const ck=e=>['pointerdown','mousedown','pointerup','mouseup','click'].forEach(k=>e.dispatchEvent(new MouseEvent(k,{bubbles:true,cancelable:true,view:window})));"
INP = "const I=()=>[...document.querySelectorAll('input')].find(e=>e.offsetParent&&(e.getAttribute('aria-label')||'').includes('개인정보처리방침'));"


def read(t):
    for _ in range(40):
        try:
            v = c.js_json(t, INP + "const i=I();return i?JSON.stringify([i.value]):''")
            if v: return json.loads(v)[0]
        except Exception: pass
        time.sleep(1)
    return None


t = c.new_tab(PAGE, profile=a.profile)
res = "FAIL"
try:
    cur = read(t)
    print("현재:", cur)
    if cur is None: raise SystemExit("RESULT: FAIL (개인정보처리방침 칸을 못 찾음 — 로그인 확인)")
    if cur == a.url: res = "ALREADY"
    elif not a.submit: res = "DRY"
    else:
        c.js_json(t, CK + INP + "const i=I();const p=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value');i.focus();p.set.call(i,%s);"
                  "for(const n of ['input','change','blur'])i.dispatchEvent(new Event(n,{bubbles:true}));return 1" % json.dumps(a.url))
        time.sleep(1)
        c.js_json(t, CK + "const b=[...document.querySelectorAll('button')].find(b=>b.offsetParent&&b.innerText.trim()=='저장'&&!b.disabled);if(b)ck(b);return b?1:0")
        time.sleep(5)
        c.js_json(t, "location.reload();return 1"); time.sleep(4)
        after = read(t)
        print("저장 뒤:", after)
        res = "OK" if after == a.url else "FAIL"
finally:
    try: c.close_tab(t)
    except Exception: pass
print(f"RESULT: {res} {a.url}")
sys.exit(0 if res in ("OK", "ALREADY", "DRY") else 1)
