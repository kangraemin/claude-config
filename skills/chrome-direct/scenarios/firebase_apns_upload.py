#!/usr/bin/env python3
"""Firebase 프로젝트의 iOS 앱에 APNs 인증 키(.p8)를 개발·프로덕션 두 칸 모두 올린다.

사용: firebase_apns_upload.py <project_id> <bundle_id> <p8경로> <key_id> <team_id>
  이미 올라간 칸은 건너뛴다(멱등). 마지막 줄 RESULT: OK dev=<..> prod=<..>
전제: Chrome Profile 1이 Firebase 콘솔에 로그인. p8은 apple_apns_key.py로 만든다.
왜 화면 조작: APNs 키 업로드는 Firebase 공개 API가 없다(2026-11-13).
함정(2026-11-13 확인):
  - 파일 칸은 input[type=file]이 없다. JS click·DataTransfer drop은 '지원되지 않는 파일 형식'으로 거절된다.
    실제 마우스 클릭(cliclick)으로 '찾아보기' → 맥 파일창에서 Cmd+Shift+G로 경로 입력 → Enter 두 번이 된다.
  - 파일 경로는 영문만(키 입력이 한글 입력기로 가지 않게 ABC로 바꾼다).
  - 파일창이 늦게 뜨면 키 입력이 Chrome '페이지에서 찾기'로 간다. 붙지 않았으면 한 번 더 한다.
모델 호출 없음: CLAUDE_P_MAX=0
"""
import os, sys, time
sys.path.insert(0, os.path.expanduser('~/.config/claude-accounts/personal/skills/chrome-direct'))
import chromectl as c


def main():
    if len(sys.argv) != 6:
        print(__doc__); return 2
    project, bundle, p8, kid, team = sys.argv[1:]
    p8 = os.path.abspath(os.path.expanduser(p8))
    url = f'https://console.firebase.google.com/project/{project}/settings/cloudmessaging/ios:{bundle}'
    t = c.new_tab(url, 'Profile 1')
    J = lambda code: c.run_js(t, code)
    try:
        time.sleep(14)
        for slot in ('개발', '프로덕션'):
            if J(f"String(document.body.innerText.includes('{slot} APNs 인증 키가 없습니다'))") != 'true':
                print(slot, 'have'); continue
            idx = 0  # 남아 있는 '업로드' 중 첫 번째가 아직 비어 있는 키 칸이다(개발 → 프로덕션 순)
            J(f"(()=>{{const b=[...document.querySelectorAll('button')].filter(x=>x.textContent.trim()==='업로드');b[{idx}].click();return 1}})()")
            time.sleep(3)
            title = J("document.querySelector('mat-dialog-container').innerText.slice(0,20)")
            if slot not in title:
                print('RESULT: FAIL dialog', title); return 1
            J(f"(()=>{{for(const [n,v] of [['authKeyId','{kid}'],['appIdPrefix','{team}']]){{const i=document.querySelector('input[name='+n+']');i.focus();i.select();document.execCommand('insertText',false,v);i.dispatchEvent(new Event('blur',{{bubbles:true}}))}}return 1}})()")
            for _ in range(3):
                c.input_source('com.apple.keylayout.ABC')
                c.rclick(t, sel='fire-file-uploader button.file-upload-browse-button'); time.sleep(3)
                c.osa('tell application "System Events" to keystroke "g" using {command down, shift down}'); time.sleep(1.5)
                c.osa(f'tell application "System Events" to keystroke "{p8}"'); time.sleep(1.2)
                c.osa('tell application "System Events" to key code 36'); time.sleep(2)
                c.osa('tell application "System Events" to key code 36'); time.sleep(3)
                if os.path.basename(p8) in J("document.querySelector('fire-file-uploader').innerText"):
                    break
            r = J("(()=>{const b=[...document.querySelectorAll('mat-dialog-container button')].find(b=>b.textContent.trim()==='업로드');if(b.disabled)return 'DISABLED';b.click();return 'ok'})()")
            if r != 'ok':
                print('RESULT: FAIL file not attached', slot); return 1
            time.sleep(7)
            print(slot, 'uploaded')
        txt = J("document.body.innerText")
        ok = all(f'{s} APNs 인증 키가 없습니다' not in txt for s in ('개발', '프로덕션'))
        print('RESULT:', 'OK' if ok else 'FAIL', f'key={kid}')
        return 0 if ok else 1
    finally:
        try: c.close_tab(t)
        except Exception: pass


if __name__ == '__main__':
    sys.exit(main())
