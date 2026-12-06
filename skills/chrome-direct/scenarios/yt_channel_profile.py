#!/usr/bin/env python3
"""[유튜브] 브랜드 채널 프로필 사진·배너·설명·키워드·거주 국가 채우기 (스튜디오).

  yt_channel_profile.py --handle H --id UC... --pic a.png --desc "글" [--banner b.png] [--keywords "a,b"] [--country 대한민국] [--profile "Profile 1"] [--submit]
  yt_channel_profile.py ... --new-name "새 이름" --new-handle newhandle   # 이름·핸들도 같이 바꿈(핸들은 14일에 2번, 12/05 koreansfirstbite→viralinasia)
  yt_channel_profile.py --handle H --id UC... --settings-only --keywords "a,b" --country 대한민국 --submit   # 키워드·나라만

흐름: youtube.com/channel_switcher에서 채널 전환 → 스튜디오 프로필 → 사진(두 번째 file-selector)·완료 → 설명 insertText → 게시 → 새로고침 확인.
Exit 0 OK, 1 실패. 마지막 줄 RESULT:.
"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chromectl as c
ap = argparse.ArgumentParser()
for k in ("handle", "id"): ap.add_argument("--" + k, required=True)
ap.add_argument("--pic"); ap.add_argument("--desc"); ap.add_argument("--settings-only", action="store_true")
ap.add_argument("--profile", default="Profile 1"); ap.add_argument("--submit", action="store_true"); ap.add_argument("--shot")
ap.add_argument("--banner"); ap.add_argument("--keywords"); ap.add_argument("--country")
ap.add_argument("--new-name"); ap.add_argument("--new-handle")
a = ap.parse_args()
if not a.settings_only and not (a.pic and a.desc): ap.error("--pic --desc 필요")
if a.settings_only and not a.submit: ap.error("--settings-only는 --submit과 함께")
if a.keywords and not a.country: ap.error("거주 국가를 비우면 키워드 저장이 안 된다(12/03 세 채널). --country도 준다")
ALL = "var all=(r,s)=>{let o=[...r.querySelectorAll(s)];r.querySelectorAll('*').forEach(e=>{if(e.shadowRoot)o=o.concat(all(e.shadowRoot,s))});return o};var V=s=>all(document,s).filter(e=>e.offsetParent);"
def js(s, t=20): return c.run_js(m, "(()=>{" + ALL + s + "})()", t)
def fail(x): print("RESULT: FAIL", x); sys.exit(1)
def wait(s, n=30):
    for _ in range(n):
        try:
            if js(s) == "ok": return True
        except Exception: pass
        time.sleep(1)
    return False
m = c.new_tab("https://www.youtube.com/channel_switcher", profile=a.profile)
if not wait("return V('ytd-account-item-renderer').length?'ok':'no'"): fail("채널 목록")
r = js("const e=V('ytd-account-item-renderer').find(e=>e.innerText.split('\\n').includes(" + json.dumps("@" + a.handle) + "));if(!e)return 'no';(e.querySelector('tp-yt-paper-icon-item')||e).click();return 'ok'")
if r != "ok": fail("채널 없음")
time.sleep(8)
URL = f"https://studio.youtube.com/channel/{a.id}/editing/profile"
BOX = "const b=V('#textbox[contenteditable=true]')[0];"
def load():
    c.run_js(m, f"location.href={json.dumps(URL)};1")
    time.sleep(6)
    return wait("return location.href.includes(" + json.dumps(a.id) + ")&&V('#textbox[contenteditable=true]').length?'ok':'no'")
if not load(): fail("스튜디오 안 열림")
if js("return V('input').some(i=>i.value===" + json.dumps(a.handle) + ")?'ok':'no'") != "ok": fail("다른 채널 화면")
time.sleep(3)
NORM = lambda t: ' '.join(str(t).split())
if not a.settings_only:
    # 12/05 완료 버튼은 열린 자르기 창 안의 마지막 버튼만 누른다(첫 버튼을 누르면 배너가 안 바뀐 채 게시됨). 파일칸 순서: 0 배너, 1 프로필 사진, 2 워터마크. shadow 밖이면 upload_file로 바로 들어간다.
    print("사진:", c.upload_file(m, a.pic, selector="input#file-selector", idx=1))
    time.sleep(5); c.front(m)  # 12/06 뒤 탭이면 자르기 창이 안 그려져 완료 버튼이 안 보임
    if not wait("const bs=V('ytcp-button,button').filter(b=>(b.innerText||'').trim()==='완료'&&b.closest('tp-yt-paper-dialog,ytcp-dialog,[role=dialog]'));const b=bs[bs.length-1];if(!b)return 'no';b.click();return 'ok'", 45): fail("사진 완료 버튼 없음")  # 12/05 다른 작업이 크롬 잠금을 쥐면 자르기 창이 15초 넘게 늦게 뜬다
    time.sleep(3)
    if a.banner:
        print("배너:", c.upload_file(m, a.banner, selector="input#file-selector", idx=0)); time.sleep(6); c.front(m)
        if not wait("const bs=V('ytcp-button,button').filter(b=>(b.innerText||'').trim()==='완료'&&b.closest('tp-yt-paper-dialog,ytcp-dialog,[role=dialog]'));const b=bs[bs.length-1];if(!b)return 'no';b.click();return 'ok'", 20): fail("배너 완료 버튼 없음")
        time.sleep(4)
    # 이름·핸들 칸: 아이디 없는 input 중 핸들 값을 가진 칸이 핸들, 그 바로 앞 칸이 이름(12/05 실측)
    FLD = "const ins=V('input').filter(i=>!i.id);const hi=ins.findIndex(i=>i.value===" + json.dumps(a.handle) + ");"
    def setf(k, v):  # 12/05 select()가 안 먹어 옛 이름 뒤에 붙음(韓国ちょいネタちょいネタ図鑑) → 다르면 값 직접 넣기
        return js(FLD + "const i=ins[hi+" + str(k) + "];if(!i)return 'no';i.focus();i.select();i.setSelectionRange&&i.setSelectionRange(0,i.value.length);document.execCommand('insertText',false," + json.dumps(v) + ");if(i.value!==" + json.dumps(v) + "){Object.getOwnPropertyDescriptor(Object.getPrototypeOf(i),'value').set.call(i," + json.dumps(v) + ")}" + "i.dispatchEvent(new Event('input',{bubbles:true,composed:true}));i.dispatchEvent(new Event('change',{bubbles:true,composed:true}));return i.value")
    if a.new_name:
        r = setf(-1, a.new_name); print("이름:", r)
        if r != a.new_name: fail("이름 칸 " + str(r))
    if a.new_handle:
        r = setf(0, a.new_handle); print("핸들:", r)
        if r != a.new_handle: fail("핸들 칸 " + str(r))
        time.sleep(6)
        print("핸들 확인 글:", js("return V('ytcp-channel-editing-handle-input, #handle-container, .handle-input').map(e=>e.innerText).join(' | ').slice(0,300)"))
    r = js(BOX + "b.focus();document.execCommand('selectAll');document.execCommand('insertText',false," + json.dumps(a.desc) + ");b.dispatchEvent(new InputEvent('input',{bubbles:true,composed:true}));b.blur();return b.innerText.trim()")
    if NORM(r) != NORM(a.desc): fail("설명 " + str(r))
    if not a.submit: print("RESULT: DRY", m); sys.exit(0)
    time.sleep(2)
    if js("const b=V('button').find(b=>b.innerText.trim()==='게시'&&!b.disabled&&b.ariaDisabled!=='true');if(!b)return 'no';b.click();return 'ok'") != "ok": fail("게시 버튼 꺼짐")
    time.sleep(15)
    if not load(): fail("새로고침")
    time.sleep(4)
    if a.new_name or a.new_handle:
        vals = js("return JSON.stringify(V('input').filter(i=>!i.id).map(i=>i.value))"); print("이름·핸들 칸:", vals)
        for v in (a.new_name, a.new_handle):
            if v and json.dumps(v, ensure_ascii=False) not in vals: fail("저장 안 됨 " + v)
    d = js(BOX + "return b.innerText.trim()"); im = js("return JSON.stringify(V('img').map(i=>i.src).filter(s=>/ggpht|googleusercontent/.test(s)).slice(0,5))")
    print("설명:", d); print("사진 주소:", im)
    if a.shot: c.shot(m, a.shot)
ok2 = True
SET = "const e=V('#settings-item').pop();if(!e)return 'no';e.click();return 'ok'"
CH = "const e=V('li').filter(e=>e.innerText.trim()==='채널').pop();if(!e)return 'no';e.click();return 'ok'"
def opens():
    if not wait(SET): fail("설정 메뉴")
    time.sleep(3)
    if not wait(CH): fail("설정 채널 칸")
    time.sleep(3)
READ = "const t=V('ytcp-dropdown-trigger').find(e=>e.innerText.includes('거주 국가'));return JSON.stringify({country:t?t.innerText:'',chips:V('ytcp-chip').map(e=>e.innerText.trim())})"
if a.keywords or a.country:
    opens()
    if a.keywords and js("return String(V('ytcp-chip').length)") == "0":
        js("const i=V('input#text-input').find(i=>i.getAttribute('aria-label')==='키워드');i.focus();document.execCommand('insertText',false," + json.dumps(a.keywords + ",") + ");i.dispatchEvent(new InputEvent('input',{bubbles:true,composed:true}));return 1")
        time.sleep(2)
    if a.country:
        js("const t=V('ytcp-dropdown-trigger').find(e=>e.innerText.includes('거주 국가'));t.click();(t.querySelector('[role=button]')||t).click();return 1"); time.sleep(3)
        if not wait("const e=V('tp-yt-paper-item').find(e=>e.innerText.trim()===" + json.dumps(a.country) + ");if(!e)return 'no';e.click();return 'ok'", 8): print("나라 목록 못 찾음")
        time.sleep(2)
    js("const b=V('button').filter(b=>b.innerText.trim()==='저장').pop();b&&b.click();return 1"); time.sleep(8)
    load(); time.sleep(3); opens(); st = js(READ); print("설정:", st)
    if a.keywords: ok2 = ok2 and all(json.dumps(k.strip(), ensure_ascii=False)[1:-1] in st for k in a.keywords.split(","))
    if a.country: ok2 = ok2 and a.country in st
ok = ok2 and (a.settings_only or NORM(d) == NORM(a.desc))
print("RESULT:", "OK" if ok else "FAIL 설명이나 설정 다름"); sys.exit(0 if ok else 1)
