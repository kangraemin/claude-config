#!/usr/bin/env python3
"""Usage: play_ad_id.py --dev <개발자ID> --app <앱ID> [--purposes 애널리틱스,광고 또는 마케팅] [--submit]
Play Console '광고 ID' 선언을 '예' + 사용 목적으로 저장한다(2026-11-14 먹맵 1.2 제출이 '광고 ID 선언이 불완전함'으로 막힘).
광고(AdMob)·Firebase를 쓰면 매니페스트에 AD_ID 권한이 병합돼 '예'가 맞다. --submit 없으면 고르기만 하고 저장하지 않는다.
저장 뒤 play_release.py ... submit --submit 으로 검토에 보낸다.
Pre: Chrome Profile 1 로그인. RESULT: SAVED | DRY | FAIL <이유>
"""
import argparse, subprocess, sys, time, json
CC = __import__('os').path.expanduser('~/.claude/skills/chrome-direct/chromectl.py')
p = argparse.ArgumentParser(); p.add_argument('--dev', required=True); p.add_argument('--app', required=True)
p.add_argument('--purposes', default='애널리틱스,광고 또는 마케팅'); p.add_argument('--submit', action='store_true')
p.add_argument('--no', action='store_true', help="매니페스트에 AD_ID가 없으면 '아니요'로 저장(목적 고르기 없음)"); a = p.parse_args()
ANS = '아니요' if a.no else '예'
def cc(*args): return subprocess.run(['python3', CC, *args], capture_output=True, text=True).stdout.strip()
url = f'https://play.google.com/console/u/0/developers/{a.dev}/app/{a.app}/app-content/ad-id-declaration'
tab = cc('newtab', url, '--profile', 'Profile 1').splitlines()[-1]; M = 'id:' + tab.split('id:')[-1]
time.sleep(10); cc('shot', '--match', M, '/tmp/play_ad_id.png')
r = cc('js', "(()=>{const y=[...document.querySelectorAll('material-radio,mat-radio-button,[role=radio]')].find(x=>x.textContent.trim()==='"+ANS+"');if(!y)return 'noradio';(y.querySelector('input')||y).click();return 'ok'})()", '--match', M)
if 'ok' not in r: print('RESULT: FAIL', r); sys.exit(1)
time.sleep(2)
names = json.dumps([] if a.no else a.purposes.split(','), ensure_ascii=False)
print(cc('js', f"(()=>{{const o=[];for(const n of {names}){{const c=[...document.querySelectorAll('material-checkbox,mat-checkbox,[role=checkbox]')].find(x=>x.textContent.trim().startsWith(n));if(!c){{o.push('no '+n);continue}}const i=c.querySelector('input');if(!(i&&i.checked))(i||c).click();o.push('ok '+n)}}return o.join(',')}})()", '--match', M))
if not a.submit: print('RESULT: DRY'); sys.exit(0)
cc('js', "(()=>{const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='저장');if(b&&!b.disabled)b.click();return 1})()", '--match', M)
time.sleep(6)
print('RESULT: SAVED' if '변경사항이 저장' in cc('js', 'document.body.innerText', '--match', M) else 'RESULT: FAIL 저장 확인 안 됨')
