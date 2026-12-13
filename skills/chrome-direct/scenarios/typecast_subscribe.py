#!/usr/bin/env python3
"""타입캐스트 베이직(월) 결제창을 결제 직전까지 준비한다.
사용법: python3 scenarios/typecast_subscribe.py [--submit]

하는 일: 요금 화면 → 베이직 '구독하기' → 월간·9,900원 확인 → 생년월일·필수 동의까지 채우고 탭을 열어 둔다.
--submit: 열려 있는 결제창에 카드(끝자리 --card)·유효기간·비밀번호 앞 2자리가 다 차 있을 때만 '결제하기'를 한 번 누른다.
사전 조건: Profile 1 크롬이 타입캐스트에 로그인돼 있어야 한다(로그인 칸은 accounts.typecast.ai iframe이라 실제 클릭 필요).
화면 조작인 이유: 구독 결제는 웹 화면에만 있다.

함정(2026-12-13)
- 카드 번호 칸을 실제로 눌러야 크롬 저장 카드가 뜬다. 고르면 맥 암호 창이 뜨고, 그동안 모든 세션의 크롬 조작이 멈춘다.
- 카드 비밀번호 앞 2자리는 자동채움이 안 된다. 사람이 넣는다. 값은 출력하지 않는다.
- '법인카드'는 비즈니스 요금제로 보내는 안내만 뜬다. 개인 카드 결제창에는 사업자번호·상호·세금계산서 칸이 없다.
- 카카오페이를 고르면 휴대폰 승인으로 끝난다(12/13 실제 결제는 이 길). 완료 화면은 /payment/callback '플랜 결제 완료!'다.
- 요금제·다음 결제일·남은 크레딧은 https://studio.typecast.ai/my-plan 에서 본다.
- 환불은 7일 이내이면서 크레딧을 안 썼을 때만 된다.
- 스튜디오 약관 4조가 자동화 프로그램으로 내용을 수집하는 것을 금지한다. 음성 내려받기는 스크립트로 만들지 않는다.
"""
import sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as m

c = m.c
URL = "https://studio.typecast.ai/pricing"
DLG = "const d=[...document.querySelectorAll('[role=dialog]')].find(d=>d.querySelector('[name=credit-card-number]'));"
STATE = DLG + """if(!d) return null; const v=n=>(d.querySelector('[name='+n+']')||{}).value||'';
const card=v('credit-card-number').replace(/[^0-9]/g,''); const b=[...d.querySelectorAll('button')].find(b=>b.innerText.trim()==='결제하기');
return {plan:/베이직/.test(d.innerText), monthly:/구독 주기\\s*월간/.test(d.innerText), price:/이번 결제 금액\\s*₩9,900(?![0-9,])/.test(d.innerText),
 card_ok:card.length>=15&&card.endsWith(%s), expiry:v('credit-expiry').length>=4, pin:v('credit-password').length===2, birth:v('credit-birth').length===6,
 agreed:[...d.querySelectorAll('[role=checkbox]')].every(e=>e.getAttribute('aria-checked')==='true'), button:!!b&&!b.disabled}"""


def main():
    import json
    state = STATE % json.dumps(args.card)
    tid = next((r[4] for r in c.tabs(with_id=True) if r[3].startswith(URL)), None)
    tid = (tid if str(tid).startswith("id:") else f"id:{tid}") if tid else None
    if args.submit:
        s = m.js(tid, state) if tid else None
        if not s or not all(s.values()):
            raise m.Blocked(f"결제 안 누름 — 안 채워진 칸이 있음: {s}")
        m.js(tid, DLG + "const b=[...d.querySelectorAll('button')].find(b=>b.innerText.trim()==='결제하기'); setTimeout(()=>__press(b),10); return 1")
        time.sleep(10)
        # 성공 화면은 아직 본 적이 없다 → 성공이라고 단정하지 않는다
        return m.emit({"pressed": True}, "PRESSED", "구독 화면에서 요금제·다음 결제일을 눈으로 확인할 것. 다시 누르지 말 것")
    if not tid:
        tid = c.new_tab(URL, args.profile)
    if not m.js(tid, state):
        m.poll(tid, "return [...document.querySelectorAll('button')].some(b=>b.innerText.trim()==='구독하기')")
        r = m.js(tid, """const e=[...document.querySelectorAll('button')].filter(b=>b.innerText.trim()==='구독하기')[0];
const t=e.parentElement.parentElement.innerText.slice(0,120); if(!/베이직/.test(t)||!/9,900/.test(t)) return 'WRONG'; __press(e); return 'ok'""")
        if r != "ok":
            raise m.Blocked("첫 '구독하기'가 베이직 9,900원이 아님 — 요금이 바뀌었는지 확인")
        m.poll(tid, DLG + "return !!d")
    s = m.js(tid, state)
    if not (s["plan"] and s["monthly"] and s["price"]):
        raise m.Blocked(f"결제창이 베이직·월간·9,900원이 아님: {s}")
    if not s["birth"]:
        m.js(tid, DLG + f"__setv(d.querySelector('[name=credit-birth]'),{json.dumps(m.personal_info()['birth6'])}); return 1")
    if not s["agreed"]:
        m.js(tid, DLG + """const l=[...d.querySelectorAll('label')].find(l=>l.innerText.trim()==='아래 내용에 모두 동의합니다');
(document.getElementById(l.htmlFor)||l.parentElement.querySelector('[role=checkbox]')).click(); return 1""")
        time.sleep(1)
    m.emit(m.js(tid, state), "READY", "카드·유효기간·비밀번호 앞 2자리는 사람이 넣고 --submit")


ap = m.parser(__doc__.splitlines()[0], submit=True)
ap.add_argument("--card", default="1360", help="결제할 카드 끝자리")
args = ap.parse_args()
args.no_fallback = True  # 결제는 Codex로 넘기지 않는다
m.run(main, args, "")
