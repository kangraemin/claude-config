#!/usr/bin/env python3
"""Apple 'Request an Expedited App Review' 폼 제출. 모델 호출 없음: CLAUDE_P_MAX=0

사용: asc_expedite.py --app-id <ASC 앱 번호> [--reason-file f] [--platform ios] [--submit]
  --submit 없으면 폼을 채우고 Send 직전까지만(DRY_RUN). 제출은 --submit 필요.
전제: Chrome Profile 1이 developer.apple.com에 로그인(로그아웃이면 RESULT: BLOCKED login, 패스키 '계속').
폼(2026-12-06 확인): https://developer.apple.com/contact/app-store/?topic=expedite
  이름·이메일·조직은 미리 채워져 있어 건드리지 않는다. 입력은 App Name(자동완성 li 클릭 → expedite_app_id_req 채워짐)과 Platform뿐.
  사유·카테고리 칸이 없다(숨은 textarea req_description_general만 있음). --reason-file은 그 칸이 보일 때만 채운다.
  제출 성공 화면: "We'll expedite review for <앱>." 확인 화면 캡처는 /tmp/asc_expedite_done.png.
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.expanduser('~/.config/claude-accounts/personal/skills/chrome-direct'))
import chromectl as c

URL = 'https://developer.apple.com/contact/app-store/?topic=expedite'
SET = ("const S=(i,v,P)=>{i.focus();Object.getOwnPropertyDescriptor(P.prototype,'value').set.call(i,v);"
       "['input','change','keyup'].forEach(n=>i.dispatchEvent(new Event(n,{bubbles:true})));};")
MC = "const MC=b=>['pointerdown','mousedown','pointerup','mouseup','click'].forEach(n=>b.dispatchEvent(new MouseEvent(n,{bubbles:true,button:0})));"


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--app-id', required=True)
    p.add_argument('--reason-file')
    p.add_argument('--platform', default='ios')
    p.add_argument('--submit', action='store_true')
    a = p.parse_args()
    t = c.new_tab(URL, 'Profile 1')
    J = lambda code: c.run_js(t, code)
    try:
        time.sleep(10)
        if 'idmsa.apple.com' in J('location.href') or J("String(!document.getElementById('expedite_app_name'))") == 'true':
            print('RESULT: BLOCKED login'); return 2
        name = J(f"(()=>{{const l=document.querySelector(\"li[data-app-id='{a.app_id}']\");return l?l.dataset.appName:''}})()")
        if not name:
            print('RESULT: FAIL app id not in team list'); return 1
        J(f"(()=>{{{SET}S(document.getElementById('expedite_app_name'),{json.dumps(name)},HTMLInputElement);return 1}})()"); time.sleep(2)
        J(f"(()=>{{{MC}const l=document.querySelector(\"li[data-app-id='{a.app_id}']\");l.style.display='block';MC(l);return 1}})()"); time.sleep(1)
        J(f"(()=>{{{SET}S(document.getElementById('expedite_app_platform'),{json.dumps(a.platform)},HTMLSelectElement);document.activeElement.blur();return 1}})()"); time.sleep(2)
        if a.reason_file:
            reason = open(a.reason_file, encoding='utf-8').read().strip()
            used = J(f"(()=>{{{SET}const t=[...document.querySelectorAll('form textarea')].find(x=>x.offsetWidth);if(!t)return 'no';S(t,{json.dumps(reason)},HTMLTextAreaElement);return 'yes'}})()")
            print('REASON_FIELD:', used)
        got = J("document.getElementById('expedite_app_id_req').value")
        print('APP:', name, got, 'platform', a.platform)
        if got != a.app_id:
            print('RESULT: FAIL app id not set'); return 1
        if not a.submit:
            print('RESULT: DRY_RUN'); return 0
        J(f"(()=>{{{MC}MC(document.getElementById('contactForm_saveButton'));return 1}})()"); time.sleep(8)
        c.shot(t, '/tmp/asc_expedite_done.png')
        txt = J("document.body.innerText.slice(0,600)")
        print(txt)
        ok = J("String(/we.ll expedite review|received|thank you/i.test(document.body.innerText))")
        print('RESULT: SUBMITTED' if ok == 'true' else 'RESULT: UNCONFIRMED (캡처 확인)')
        return 0 if ok == 'true' else 1
    finally:
        try: c.close_tab(t)
        except Exception: pass


if __name__ == '__main__':
    sys.exit(main())
