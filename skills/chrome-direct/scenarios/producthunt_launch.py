#!/usr/bin/env python3
"""[Submit] Product Hunt 런치 초안 → 예약. 이미 로그인된 탭 기준 정리(실행 가능한 최소 스크립트).
  producthunt_launch.py --url https://mukmap.kr/en --name MukMap --tagline T --desc-file d.txt --comment-file c.txt --tags Travel,Maps,"Food & Drink" [--date "Nov 12"] [--submit]
로그인: /login 에서 'Sign in with X'(Profile 1은 X 로그인돼 있음)·GitHub도 가능. 가입 직후 이메일 확인(gmail_code.py --no-fallback로 /my/confirm?token= 링크, `gmail_search.py --open 1` 출력의 URL 사용).
함정: 입력칸은 React라 fill만으로 Continue가 안 켜짐 → 이름·태그라인·설명 입력 뒤 rclick으로 칸을 차례로 눌러 blur 시킨다. 태그는 검색창 execCommand insertText 후 button dispatch. 역할 'I made this'는 press. 첫 댓글은 .tiptap.ProseMirror에 execCommand. 예약 날짜 버튼→'Confirm scheduled date'.
"""
import time
from _common import parser, run, tab, emit
ap = parser(__doc__, submit=True)
for k in ("url", "name", "tagline", "desc-file", "comment-file", "tags"): ap.add_argument("--" + k, required=True)
ap.add_argument("--date", default="Nov 12")
a = ap.parse_args()
import chromectl as c
MS = "for(const ty of ['pointerdown','mousedown','pointerup','mouseup','click']) b.dispatchEvent(new MouseEvent(ty,{bubbles:true}));"

def main():
    with tab("https://www.producthunt.com/posts/new", a) as t:
        time.sleep(5)
        if "login" in c.js_json(t, "return location.href"):
            emit({}, "BLOCKED", "Product Hunt 로그인 필요"); raise SystemExit(2)
        c.fill(t, "input[name=url]", a.url); c.press(t, text="Get started"); time.sleep(9)
        c.fill(t, "input[name=name]", a.name); c.fill(t, "input[name=tagline]", a.tagline)
        c.fill(t, "textarea[name=description]", open(a.desc_file).read())
        for s in ("input[name=name]", "textarea[name=description]", "input[name=tagline]"):
            c.rclick(t, sel=s); time.sleep(1)
        time.sleep(3); c.rclick(t, text="Continue"); time.sleep(8)
        c.press(t, text="Add launch tags"); time.sleep(2)
        P = "const i=document.querySelector(\"input[placeholder*='Search launch tags']\");"
        for q in a.tags.split(","):
            c.js_json(t, P + "i.focus();i.select();document.execCommand('insertText',false,%r);return 1" % q); time.sleep(2.5)
            c.js_json(t, "const b=[...document.querySelectorAll('button')].find(b=>b.innerText.trim()===%r);if(b){%s}return 1" % (q, MS)); time.sleep(1.5)
        c.js_json(t, "const b=[...document.querySelectorAll('button')].find(b=>b.innerText.trim()==='Done');if(b){%s}return 1" % MS)
        c.press(t, text="I made this"); time.sleep(2)
        c.js_json(t, "const e=document.querySelector('.tiptap.ProseMirror');e.focus();document.execCommand('insertText',false,%r);return 1" % open(a.comment_file).read())
        if a.submit:
            c.press(t, text="Schedule launch"); time.sleep(4)
            c.js_json(t, "const b=[...document.querySelectorAll('button')].find(b=>/%s/.test(b.innerText.replace(/\\n/g,' ')));if(b){%s}return 1" % (a.date.replace(" ", r"\s*"), MS)); time.sleep(2)
            c.press(t, text="Confirm scheduled date"); time.sleep(6)
        emit({"text": c.js_json(t, "return document.body.innerText.slice(0,200)")}, "SCHEDULED" if a.submit else "DRY_RUN")

run(main, a, "Product Hunt 런치 초안 작성 후 예약")
