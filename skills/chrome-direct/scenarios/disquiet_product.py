#!/usr/bin/env python3
"""[Submit] 디스콰이엇(disquiet.io) 프로덕트 등록 → 승인 요청.
  disquiet_product.py --name 먹맵 --tagline T --desc-file d.txt --url https://mukmap.kr/ --thumb a.png [--image b.png] [--submit]
로그인 필요: 이메일 매직링크(가입/로그인 → Turnstile은 탭을 앞으로 띄워 토큰 생성 대기 → gmail_code.py "from:disquiet" --link disquiet.io --newer 1h --no-fallback 로 링크) → 이용 동의 → 프로필 name 필수.
흐름: /products/new 초안(이름·소개·URL·썸네일) → edit 화면에서 프로덕트 이미지 1장 이상(필수) → 저장 → submit_for_approval. 승인 대기중이 최종.
"""
import sys, time
from _common import parser, run, tab, emit

ap = parser(__doc__, submit=True)
ap.add_argument("--name", required=True); ap.add_argument("--tagline", required=True)
ap.add_argument("--desc-file", required=True); ap.add_argument("--url", required=True)
ap.add_argument("--thumb", required=True); ap.add_argument("--image")
a = ap.parse_args()
import chromectl as c

def main():
    with tab("https://disquiet.io/products/new", a) as t:
        time.sleep(4)
        if "login" in c.js_json(t, "return location.href"):
            emit({}, "BLOCKED", "디스콰이엇 로그인 필요(매직링크)"); raise SystemExit(2)
        f = lambda n: "[name='disquiet_product[%s]']" % n
        c.fill(t, f("name"), a.name); c.fill(t, f("tagline"), a.tagline)
        c.fill(t, f("description"), open(a.desc_file).read()); c.fill(t, f("url"), a.url)
        c.upload_file(t, a.thumb, selector=f("thumbnail"), idx=0, accept=None)
        c.js_json(t, "document.querySelector(\"%s\").form.querySelector('[name=commit]').click();return 1" % f("name")); time.sleep(7)
        c.upload_file(t, a.image or a.thumb, selector="[name='disquiet_product[new_images][]']", idx=0, accept=None)
        c.js_json(t, "document.querySelector('[name=commit]').click();return 1"); time.sleep(6)
        if a.submit:
            c.js_json(t, "document.querySelector('[name=submit_for_approval]').click();return 1"); time.sleep(6)
        emit({"url": c.js_json(t, "return location.href"), "text": c.js_json(t, "return document.body.innerText.slice(0,120)")}, "SUBMITTED" if a.submit else "DRY_RUN")

run(main, a, "disquiet.io 프로덕트 등록 후 승인 요청까지")
