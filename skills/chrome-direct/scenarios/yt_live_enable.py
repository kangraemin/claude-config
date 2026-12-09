#!/usr/bin/env python3
"""[유튜브] 브랜드 채널 라이브 스트리밍 켜기 (전화 인증 문자 → 코드 → 스트리밍 액세스 요청). 12/09 AI Plays GTA Live에서 만듦.

  yt_live_enable.py send --handle H --id UC... --phone 010-0000-0000   # 채널 전환 → youtube.com/verify → 번호 넣고 문자 보내기
  yt_live_enable.py code 123456 --id UC...                              # 열린 verify 탭에 코드 넣고 제출 → 스튜디오 라이브 '요청'

- 번호 칸은 '대한민국'이 아닌 type=text input. execCommand insertText + input/keyup 이벤트라야 '다음'이 켜진다(값만 넣으면 꺼진 채).
- 스튜디오 /livestreaming의 '요청'을 누르면 전화 인증 안 된 채널은 '인증' 창이 뜬다. 그 '인증' 합성 클릭은 새 탭을 안 열어 youtube.com/verify로 직접 간다.
- 전화번호 1개당 1년에 계정 2개까지만 인증된다(브랜드 채널도 계정 하나로 센다).
- 요청 뒤 최대 24시간 대기. Exit 0 OK, 1 실패. 마지막 줄 RESULT:.
"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chromectl as c
ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=["send", "code"]); ap.add_argument("value", nargs="?")
ap.add_argument("--handle"); ap.add_argument("--id", required=True); ap.add_argument("--phone"); ap.add_argument("--profile", default="Profile 1")
a = ap.parse_args()
ALL = "var all=(r,s)=>{let o=[...r.querySelectorAll(s)];r.querySelectorAll('*').forEach(e=>{if(e.shadowRoot)o=o.concat(all(e.shadowRoot,s))});return o};var V=s=>all(document,s).filter(e=>e.offsetParent);"
def js(m, s, t=20): return c.run_js(m, "(()=>{" + ALL + s + "})()", t)
def click(m, label): return js(m, "const b=V('ytcp-button,button,a').filter(b=>(b.innerText||'').trim()===" + json.dumps(label) + ").pop();if(!b)return 'no';b.click();return 'ok'")
def typ(m, sel, v): return js(m, "const i=" + sel + ";if(!i)return 'noinput';i.focus();i.click();document.execCommand('insertText',false," + json.dumps(v) + ");if(i.value!==" + json.dumps(v) + ")Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(i," + json.dumps(v) + ");['input','keyup','change'].forEach(t=>i.dispatchEvent(new Event(t,{bubbles:true})));return i.value")
def body(m): return c.run_js(m, "document.body.innerText.slice(0,800)")
if a.mode == "send":
    if not (a.handle and a.phone): ap.error("send는 --handle --phone 필요")
    m = c.new_tab("https://www.youtube.com/channel_switcher", profile=a.profile)
    for _ in range(30):
        if js(m, "return V('ytd-account-item-renderer').length?'ok':'no'") == "ok": break
        time.sleep(1)
    if js(m, "const e=V('ytd-account-item-renderer').find(e=>e.innerText.split('\\n').includes(" + json.dumps("@" + a.handle) + "));if(!e)return 'no';(e.querySelector('tp-yt-paper-icon-item')||e).click();return 'ok'") != "ok":
        print("RESULT: FAIL 채널 전환"); sys.exit(1)
    time.sleep(8)
    c.run_js(m, "location.href='https://www.youtube.com/verify';1"); time.sleep(10); c.front(m)
    t = body(m)
    if "2/2" in t: print("RESULT: OK 이미 문자 보냄", m); sys.exit(0)
    if "1/2" not in t: print("화면:", t); print("RESULT: OK 인증 화면 아님(이미 인증됐을 수 있음)", m); sys.exit(0)
    print("번호:", typ(m, "[...document.querySelectorAll('input[type=text]')].find(x=>x.value!=='대한민국')", a.phone)); time.sleep(2)
    click(m, "다음"); time.sleep(10)
    t = body(m); print("화면:", t)
    ok = "2/2" in t
    print("RESULT:", "OK 문자 보냄" if ok else "FAIL 문자", m); sys.exit(0 if ok else 1)
try:
    tid = next(x[4] for x in c.tabs(with_id=True) if "youtube.com/verify" in x[3])
except StopIteration:
    print("RESULT: FAIL verify 탭 없음(send부터)"); sys.exit(1)
m = "id:" + tid
c.front(m)
print("코드:", typ(m, "[...document.querySelectorAll('input')].filter(x=>x.offsetParent&&x.type!=='hidden'&&x.type!=='radio').pop()", a.value)); time.sleep(2)
click(m, "제출"); time.sleep(8); print("인증 뒤:", body(m))
c.run_js(m, "location.href=" + json.dumps(f"https://studio.youtube.com/channel/{a.id}/livestreaming") + ";1"); time.sleep(12); c.front(m)
r = click(m, "요청"); print("요청:", r); time.sleep(10)
t = c.run_js(m, "document.body.innerText.slice(0,1500)"); print("스튜디오:", t)
bad = "전화번호를 인증" in t
print("RESULT:", "FAIL 아직 인증 안 됨" if bad else "OK 요청됨(최대 24시간)"); sys.exit(1 if bad else 0)
