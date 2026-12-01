#!/usr/bin/env python3
"""APNs(애플 푸시 알림) 인증 키(.p8)를 만든다. 환경 Sandbox & Production, 팀 전체(Team Scoped).

사용: apple_apns_key.py <key_name> --out <p8경로> [--submit]
  --submit 없으면 같은 이름 키가 있는지만 본다. 있으면 다시 만들지 않는다(키 파일은 한 번만 받을 수 있다).
전제: Chrome Profile 1에 Apple Developer 로그인(로그아웃이면 RESULT: BLOCKED login, apple_siwa_setup.py 로그인 메모 참고).
왜 화면 조작: APNs 키는 App Store Connect API로 만들 수 없다.
화면(2026-11-13 확인): authkeys/add → 'Apple Push Notifications service (APNs)' 줄 체크 → Configure →
  select#environment-select(sandbox/production/…), select#restriction-select(team/topic) → Save → Continue → Register → Download.
  한 팀에 APNs 키는 개수 제한이 있다. 하나로 모든 앱에 쓴다.
모델 호출 없음: CLAUDE_P_MAX=0
"""
import argparse, json, os, shutil, sys, time
sys.path.insert(0, os.path.expanduser('~/.config/claude-accounts/personal/skills/chrome-direct'))
import chromectl as c

BASE = 'https://developer.apple.com/account/resources/'
SET = ("const S=(i,v,P)=>{i.focus();Object.getOwnPropertyDescriptor(P.prototype,'value').set.call(i,v);"
       "['input','change','blur'].forEach(n=>i.dispatchEvent(new Event(n,{bubbles:true})));};")
ROW = ("const R=t=>{const w=document.createTreeWalker(document.querySelector('main'),NodeFilter.SHOW_TEXT);let n;"
       "while(n=w.nextNode()){if(n.textContent.trim().startsWith(t)){let e=n.parentElement;while(e&&!e.querySelector('input[type=checkbox]'))e=e.parentElement;return e}}return null};")


def main():
    p = argparse.ArgumentParser()
    p.add_argument('key_name')
    p.add_argument('--out', required=True)
    p.add_argument('--submit', action='store_true')
    a = p.parse_args()
    t = c.new_tab(BASE + 'authkeys/list', 'Profile 1')
    J = lambda code: c.run_js(t, code)

    def btn(label):
        return J(f"(()=>{{const b=[...document.querySelectorAll('button,a')].find(x=>x.textContent.trim()==={json.dumps(label)}&&!x.disabled);if(!b)return 'NOBTN';b.click();return 'ok'}})()")

    try:
        time.sleep(8)
        if 'idmsa.apple.com' in J('location.href'):
            print('RESULT: BLOCKED login'); return 2
        if J(f"String(document.body.innerText.includes({json.dumps(a.key_name)}))") == 'true':
            print('KEY: have'); print('RESULT: OK exists'); return 0
        print('KEY: missing')
        if not a.submit:
            print('RESULT: DRY_RUN'); return 0
        J(f"location.href={json.dumps(BASE + 'authkeys/add')};1"); time.sleep(7)
        J(f"(()=>{{{SET}S(document.getElementById('name'),{json.dumps(a.key_name)},HTMLInputElement);return 1}})()")
        J(f"(()=>{{{ROW}const r=R('Apple Push Notifications service');const cb=r.querySelector('input[type=checkbox]');if(!cb.checked)cb.click();return 1}})()"); time.sleep(1)
        J(f"(()=>{{{ROW}const r=R('Apple Push Notifications service');let e=r;while(e&&!e.querySelector('button'))e=e.parentElement;e.querySelector('button').click();return 1}})()"); time.sleep(4)
        opts = J("JSON.stringify([...document.querySelectorAll('#environment-select option')].map(o=>[o.value,o.textContent.trim()]))")
        both = [v for v, txt in json.loads(opts) if '&' in txt]
        if not both:
            print('RESULT: FAIL environment options', opts); return 1
        J(f"(()=>{{{SET}S(document.getElementById('environment-select'),{json.dumps(both[0])},HTMLSelectElement);S(document.getElementById('restriction-select'),'team',HTMLSelectElement);return 1}})()"); time.sleep(1)
        btn('Save'); time.sleep(3); btn('Continue'); time.sleep(4); btn('Register'); time.sleep(6)
        kid = J("(()=>{const m=document.body.innerText.match(/Key ID:?\\s*([A-Z0-9]{10})/);return m?m[1]:''})()")
        if not kid:
            print('RESULT: FAIL no key id'); print(J("document.querySelector('main').innerText.slice(0,800)")); return 1
        btn('Download'); time.sleep(6)
        src = os.path.expanduser(f'~/Downloads/AuthKey_{kid}.p8')
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        shutil.move(src, a.out); os.chmod(a.out, 0o600)
        print('KEY_ID:', kid); print('RESULT: OK'); return 0
    finally:
        try: c.close_tab(t)
        except Exception: pass


if __name__ == '__main__':
    sys.exit(main())
