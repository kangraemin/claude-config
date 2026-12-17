#!/usr/bin/env python3
# CLAUDE_P_MAX=0
"""[저장] Play Console 앱 콘텐츠: 남은 선언 보기 + 데이터 보안 설문을 CSV로 채우기 (LLM 없이).

  play_data_safety.py <app_id> status                       # 남은 선언(주의 필요)과 화면 글만 읽음
  play_data_safety.py <app_id> export-help                   # CSV 얻는 법
  play_data_safety.py <app_id> csv <data_safety.csv> [--submit]
공통: [--dev 8396615316670096970] [--profile "Profile 1"]

CSV는 같은 화면의 'CSV 파일로 내보내기' 양식(4열째 답 칸만 채움). 가져오기는 확인 창이 두 번 뜬다.
--submit 없으면 5단계(미리보기)까지만 가고 저장하지 않는다. 있으면 마지막 '저장'(게시 개요에 담김, 심사로 보내지 않음).
개인정보처리방침 주소가 없으면 마지막 '저장'이 잠긴다 → play_privacy_url.py 먼저.
처음 씀: 2026-12-17 Drape Color(com.oguriworks.huematch). 마지막 줄 RESULT: OK|DRY|FAIL
"""
import sys, os, time, json, argparse, tempfile
sys.path.insert(0, os.path.expanduser("~/.claude/skills/chrome-direct"))
import chromectl as c
ap = argparse.ArgumentParser()
ap.add_argument("app_id"); ap.add_argument("cmd", choices=["status", "csv", "export-help"]); ap.add_argument("csv", nargs="?")
ap.add_argument("--dev", default="8396615316670096970"); ap.add_argument("--profile", default="Profile 1"); ap.add_argument("--submit", action="store_true")
a = ap.parse_args()
if a.cmd == "export-help": print(__doc__); sys.exit()
if a.cmd == "csv" and not (a.csv and os.path.exists(a.csv)): sys.exit("RESULT: FAIL csv 파일 없음")
png = os.path.join(tempfile.gettempdir(), "play_ds.png")
PRE = ("const V=e=>e&&e.getClientRects().length>0;const T=e=>(e.innerText||'').replace(/\\s+/g,' ').trim();"
       "const CK=e=>['pointerdown','mousedown','pointerup','mouseup','click'].forEach(k=>e.dispatchEvent(new MouseEvent(k,{bubbles:true,cancelable:true,view:window})));"
       "const B=s=>[...document.querySelectorAll('button')].filter(V).filter(b=>T(b)==s&&!b.disabled&&b.getAttribute('aria-disabled')!='true').pop();")
page = "overview" if a.cmd == "status" else "data-privacy-security"
t = c.new_tab("https://play.google.com/console/u/0/developers/%s/app/%s/app-content/%s" % (a.dev, a.app_id, page), a.profile)
def shot():
    for _ in range(3):
        try: return c.shot(t, png)
        except Exception: time.sleep(1.5)
def J(code, w=0):
    r = c.run_js(t, "(()=>{try{" + PRE + code + "}catch(e){return 'ERR '+e.message}})()", 60)
    if w: time.sleep(w); shot()
    return r
def until(code, n=40):
    for _ in range(n):
        r = J(code)
        if r and not str(r).startswith("ERR"): return r
        shot(); time.sleep(1)
def press(s, w=5): return J("const b=B(%s);if(!b)return 'no';CK(b);return 'ok'" % json.dumps(s), w)
BODY = "return T(document.querySelector('[role=main],main')||document.body)"
res = "FAIL"
try:
    if a.cmd == "status":
        until("return /조치됨/.test(document.body.innerText)?'1':''"); time.sleep(3)
        s = J(BODY); i = s.find("앱 콘텐츠 앱의"); print(s[max(i, 0):][:1500]); res = "OK"
    else:
        if not until("return [...document.querySelectorAll('button')].filter(V).some(b=>/CSV에서 가져오기/.test(T(b)))?'1':''"): raise SystemExit("화면 안 열림")
        time.sleep(2); J("CK([...document.querySelectorAll('button')].filter(V).find(b=>/CSV에서 가져오기/.test(T(b))));return 1", 4)
        print("파일:", c.upload_file(t, a.csv, mime="text/csv", accept="csv")); time.sleep(5)
        print("가져오기:", press("가져오기", 7)); print("확인 창:", press("가져오기", 8))
        for _ in range(6):
            s = J(BODY)
            if "5/5단계" in s: break
            r = press("다음", 6)
            if r != "ok": raise SystemExit("다음이 잠김 — 답이 빠진 질문이 있음: " + s[-600:])
        if "5/5단계" not in J(BODY): raise SystemExit("미리보기까지 못 감")
        print(J(BODY)[-900:])
        if not a.submit: res = "DRY"
        else:
            if press("저장", 8) != "ok": raise SystemExit("저장이 잠김 — 개인정보처리방침 주소부터 확인")
            res = "OK" if "변경사항이 저장되었습니다" in J("return document.body.innerText") else "FAIL"
except SystemExit as e: print("멈춤:", e)
finally:
    try: c.run_js(t, "window.onbeforeunload=null;const P=BeforeUnloadEvent.prototype;P.preventDefault=function(){};Object.defineProperty(P,'returnValue',{configurable:true,get(){return ''},set(){}});1", 8); c.close_tab(t)
    except Exception: pass
print("RESULT:", res)
