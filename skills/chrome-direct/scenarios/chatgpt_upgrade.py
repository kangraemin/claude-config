#!/usr/bin/env python3
"""ChatGPT 요금제 업그레이드 (로그인된 실제 크롬 계정).
사용: python3 chatgpt_upgrade.py [100|200|500] [--pay]
- 세금 ID(사업자번호)·청구 이름은 pay.openai.com 청구 정보에 이미 등록돼 있어야 한다(결제 전 확인).
- --pay 없으면 '플랜 변경 확인' 창의 금액만 읽고 멈춘다.
- -1743(Apple 이벤트 권한)이면 _common.relay_if_denied가 Ghostty로 다시 돈다.
"""
import sys, time, subprocess, os
HERE = os.path.dirname(os.path.abspath(__file__))
CTL = [sys.executable, os.path.join(HERE, '..', 'chromectl.py')]
try:
    from _common import relay_if_denied; relay_if_denied()
except Exception:
    pass
tier = next((a for a in sys.argv[1:] if a in ('100', '200', '500')), '100')
pay = '--pay' in sys.argv

def c(*a):
    return subprocess.run(CTL + list(a), capture_output=True, text=True).stdout.strip()

def click_text(t, m='chatgpt.com'):
    js = ("(()=>{const u=[...document.querySelectorAll('button,a')].find(x=>x.innerText.trim()==='%s');"
          "if(u)u.click();return u?'ok':'none'})()" % t)
    return c('js', js, '--match', m)

c('newtab', 'https://chatgpt.com/#pricing'); time.sleep(7)
print('tier', tier, click_text(tier))
time.sleep(2)
print('upgrade', click_text('Pro로 업그레이드')); time.sleep(6)
txt = c('text', '--match', 'chatgpt.com')
i = txt.find('플랜 변경 확인')
print(txt[i:i+400] if i >= 0 else '확인 창 없음:\n' + txt[:600])
if pay and i >= 0:
    print('pay', click_text('지금 결제')); time.sleep(12)
    print('완료' if '업그레이드했습니다' in c('text', '--match', 'chatgpt.com') else '완료 문구 못 찾음(캡처로 확인)')
