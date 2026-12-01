#!/usr/bin/env python3
"""[제출] 네이버 클라우드(NCP) Maps Application의 'Web 서비스 URL'에 주소를 더한다(네이버 지도 JS 인증은 origin 단위).

  ncp_maps_web_url.py mukmap https://mukmap-dev.remin1994.workers.dev           # DRY_RUN: 지금 목록만
  ncp_maps_web_url.py mukmap https://mukmap-dev.remin1994.workers.dev --submit  # 더하고 저장
로그인은 ~/.claude/.env NCP_LOGIN_EMAIL / NCP_PASSWORD(이메일 가입 계정, 네이버 간편 로그인은 팝업이 막혀 안 씀).
앱의 ⋮ 메뉴와 'Application 수정'은 합성 클릭을 무시해 rclick(실제 마우스)으로 누른다. 최대 10개.
tmux -L gh 창에서 돌린다. 2026-11-08 mukmap 개발 사이트.
"""
import time
from _common import Blocked, emit, parser, run, tab
import chromectl as c

ap = parser(__doc__, submit=True)
ap.add_argument("app")
ap.add_argument("url")
a = ap.parse_args()

LIST = """const i=document.querySelector('input[placeholder^="Web 서비스 URL"]');let s=i;for(let k=0;k<6;k++)s=s.parentElement;
const t=s.innerText;const m=t.split('Web 서비스 URL(최대 10개)')[1]||'';return m.split('Android')[0].split('\\n').map(x=>x.trim()).filter(x=>/^https?:/.test(x))"""


def main():
    with tab("https://console.ncloud.com/maps/application", a) as tid:
        time.sleep(6)
        if "auth.ncloud.com" in c.run_js(tid, "location.href"):
            c.fill(tid, "input[type=email],input[name=username],input[placeholder*='아이디']", c.secret("NCP_LOGIN_EMAIL"))
            c.fill(tid, "input[type=password]", c.secret("NCP_PASSWORD"))
            c.run_js(tid, "setTimeout(()=>[...document.querySelectorAll('button')].find(b=>b.innerText.trim()=='로그인').click(),10);1")
            time.sleep(10)
            if "auth.ncloud.com" in c.run_js(tid, "location.href"):
                raise Blocked("LOGIN_FAILED (2단계 인증·비번 변경?)")
            c.goto(tid, "https://console.ncloud.com/maps/application"); time.sleep(12)
        for _ in range(10):
            if c.run_js(tid, "document.querySelectorAll('span[title]').length") not in ("0", 0): break
            time.sleep(2)
        ok = c.run_js(tid, f"""(()=>{{const s=[...document.querySelectorAll('span[title]')].find(x=>x.title=={c.q(a.app)});if(!s)return 'NO';s.click();return 'OK'}})()""")
        if ok != "OK":
            raise Blocked(f"NO_APP {a.app}")
        time.sleep(2)
        c.rclick(tid, sel="li.on button.colorless"); time.sleep(2)
        c.rclick(tid, text="Application 수정"); time.sleep(5)
        if "/modify/" not in c.run_js(tid, "location.href"):
            raise RuntimeError("수정 화면이 안 열림")
        urls = c.js_json(tid, LIST)
        want = a.url.rstrip("/")
        if any(u.rstrip("/") == want for u in urls):
            emit({"urls": urls}, "EXISTS", a.app); return
        if len(urls) >= 10:
            raise Blocked("FULL (최대 10개)")
        if not a.submit:
            emit({"urls": urls, "add": a.url}, "DRY_RUN", a.app); return
        c.fill(tid, 'input[placeholder^="Web 서비스 URL"]', a.url)
        c.run_js(tid, """(()=>{const i=document.querySelector('input[placeholder^="Web 서비스 URL"]');let s=i;for(let k=0;k<4&&!s.querySelector('button');k++)s=s.parentElement;s.querySelector('button').click();return 1})()""")
        time.sleep(1.5)
        urls = c.js_json(tid, LIST)
        if not any(u.rstrip("/") == want for u in urls):
            raise RuntimeError(f"추가 안 됨 {urls}")
        c.run_js(tid, "setTimeout(()=>[...document.querySelectorAll('button')].filter(b=>b.offsetParent&&b.innerText.trim()=='저장').pop().click(),10);1")
        time.sleep(4)
        # 확인 창이 뜨면 확인
        try:
            c.run_js(tid, "setTimeout(()=>{const b=[...document.querySelectorAll('button')].filter(b=>b.offsetParent&&/^(확인|예)$/.test(b.innerText.trim())).pop();b&&b.click()},10);1")
        except Exception:
            pass
        time.sleep(4)
        emit({"urls": urls, "href": c.run_js(tid, "location.href")}, "SUBMITTED", a.app)


run(main, a, f"네이버 클라우드 콘솔 Maps > Application에서 {a.app} 앱의 Web 서비스 URL 목록을 읽기만 한다.")
