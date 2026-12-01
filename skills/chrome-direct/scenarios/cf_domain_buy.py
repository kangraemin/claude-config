#!/usr/bin/env python3
"""[제출·결제] Cloudflare Registrar에서 도메인을 산다(로그인된 대시보드, 저장된 카드).
사용자가 "사"라고 콕 집은 경우에만 --submit. 없으면 가격·결제수단만 출력(DRY_RUN).

  cf_domain_buy.py testedmarkets.com            # 검색 결과 가격·checkout 화면까지 보고 멈춤
  cf_domain_buy.py testedmarkets.com --submit   # 약관 체크 2개 + 'Register domain' 클릭 → success 확인

흐름(2026-11-11 testedmarkets.com $11.17 구매로 확인):
  /domains/registrations/purchase → 검색창(placeholder 'Search for a domain name')에 입력+Enter
  → 'Buy now'는 합성 클릭이 안 먹어 실제 클릭(rclick), 첫 번째가 정확히 일치하는 도메인
  → /domains/registrations/checkout 'Continue to payment'(rclick)
  → /checkout/payment: 저장 카드 표시, 체크박스 2개(JS click OK), 'Register domain'(rclick)
  → /domains/registrations/success?domainName=...&orderId=...
whois 반영은 몇 분 늦다. 확인은 /domains/registrations 목록의 Active.
tmux -L gh 창에서 실행(기본 tmux 서버는 Chrome Apple 이벤트 -1743).
"""
import time
from _common import Blocked, emit, parser, tab
import chromectl as c

ap = parser(__doc__, submit=True)
ap.add_argument("domain")
ap.add_argument("--account", default="c023da92383ce204b357f6f18b86eb86")
ap.add_argument("--max-usd", type=float, default=20.0, help="이 값보다 비싸면(프리미엄) 멈춤")
a = ap.parse_args()
a.no_fallback = True  # 결제는 Codex로 넘기지 않는다
TXT = "document.body.innerText"


def main():
    D = a.domain.lower()
    with tab(f"https://dash.cloudflare.com/{a.account}/domains/registrations/purchase", a) as tid:
        time.sleep(12)
        if "/login" in c.run_js(tid, "location.href"):
            raise Blocked("LOGIN_NEEDED")
        sel = "input[placeholder='Search for a domain name']"
        c.fill(tid, sel, D); time.sleep(1)
        c.run_js(tid, f"document.querySelector(\"{sel}\").dispatchEvent(new KeyboardEvent('keydown',{{key:'Enter',bubbles:true}}));1")
        time.sleep(10)
        t = c.run_js(tid, TXT)
        i = t.find("Results")
        first = t[i:i + 200].replace("\n", "")
        name = D.split(".")[0]; tld = "." + D.split(".", 1)[1]
        if name not in first.replace(" ", "") or tld not in first:
            raise Blocked(f"NOT_AVAILABLE_OR_NOT_FIRST: {first[:120]}")
        price = float(first.split("$")[1].split("R")[0])
        if price > a.max_usd:
            raise Blocked(f"PRICE_TOO_HIGH ${price}")
        c.rclick(tid, text="Buy now"); time.sleep(10)
        t = c.run_js(tid, TXT)
        if D not in t or "Continue to payment" not in t:
            raise RuntimeError("checkout 화면이 아님")
        c.rclick(tid, text="Continue to payment"); time.sleep(12)
        card = c.run_js(tid, "(document.body.innerText.match(/Card ending in \\d+/)||[''])[0]")
        info = {"domain": D, "usd": price, "card": card}
        if not a.submit:
            emit(info, "DRY_RUN", f"{D} ${price} {card}"); return
        c.run_js(tid, "[...document.querySelectorAll('input[type=checkbox]')].forEach(x=>{if(!x.checked)x.click()});1")
        c.rclick(tid, text="Register domain")
        for _ in range(30):
            time.sleep(2)
            u = c.run_js(tid, "location.href")
            if "/success" in u:
                emit({**info, "url": u}, "SUBMITTED", f"{D} ${price}"); return
        raise RuntimeError("success 화면이 안 나옴")


if __name__ == "__main__":
    from _common import run
    run(main, a, f"Cloudflare Registrar {a.domain} 구매(결제 단계라 대체 실행 없음)")
