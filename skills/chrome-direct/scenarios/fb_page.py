#!/usr/bin/env python3
"""[페이스북] 로그인된 개인 계정 아래 페이지 만들기 (12/02 Idol Unscripted, fb_signup.py 다음 단계).

  fb_page.py --profile "Profile 18" --name "Idol Unscripted" --category "엔터테인먼트 웹사이트" \
      --search 엔터테인먼트 --bio "..." [--submit]

- 칸은 React 값 대입(value setter + input 이벤트). 화면 잠김에도 된다.
- 첫 input은 페이스북 검색창이다. 보이는 input 순서: [검색, 페이지 이름, 카테고리] + textarea 소개.
- 카테고리 목록은 option.click()이 안 먹는다 → 카테고리 input에 KeyboardEvent ArrowDown(첫 항목 선택) → Enter.
- 12/02 가입 당일 새 계정은 어떤 이름이든 "페이지 이름은 올바르지 않습니다"로 거절됐다(새 계정 제한 추정). 며칠 뒤 다시.
Exit 0 OK, 1 실패. 마지막 줄 RESULT:.
"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chromectl as c

ap = argparse.ArgumentParser()
ap.add_argument("--profile", required=True)
ap.add_argument("--name", required=True)
ap.add_argument("--category", required=True)
ap.add_argument("--search", required=True, help="카테고리 검색어(목록 첫 항목이 --category 여야 함)")
ap.add_argument("--bio", default="")
ap.add_argument("--match")
ap.add_argument("--submit", action="store_true")
a = ap.parse_args()
m = a.match or c.new_tab("https://www.facebook.com/pages/creation/?ref_type=launch_point", profile=a.profile)
if a.match:
    c.goto(m, "https://www.facebook.com/pages/creation/?ref_type=launch_point")
time.sleep(10)
S = ("const set=(i,v)=>{const p=i.tagName=='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;"
     "Object.getOwnPropertyDescriptor(p,'value').set.call(i,v);i.dispatchEvent(new Event('input',{bubbles:true}));};"
     "const v=[...document.querySelectorAll('input,textarea')].filter(i=>i.offsetWidth>0);")
c.run_js(m, "(()=>{" + S + f"v[1].focus();set(v[1],{json.dumps(a.name)});const t=v.find(x=>x.tagName=='TEXTAREA');"
         f"if(t){{t.focus();set(t,{json.dumps(a.bio)})}};const k=document.querySelector('input[aria-label=\"카테고리(필수)\"]');"
         f"k.focus();set(k,{json.dumps(a.search)});return 1}})()")
time.sleep(4)
first = c.run_js(m, "(()=>{const o=[...document.querySelectorAll('[role=option]')].filter(o=>o.offsetWidth>0)[0];return o?o.innerText.trim():''})()")
if first != a.category:
    print("카테고리 첫 항목:", first); print("RESULT: FAIL 검색어를 바꿔라"); sys.exit(1)
K = ("const i=document.querySelector('input[aria-label=\"카테고리(필수)\"]');i.focus();"
     "const kd=(key,code)=>i.dispatchEvent(new KeyboardEvent('keydown',{key,code:key,keyCode:code,which:code,bubbles:true}));")
c.run_js(m, "(()=>{" + K + "kd('ArrowDown',40);return 1})()"); time.sleep(1)
c.run_js(m, "(()=>{" + K + "kd('Enter',13);return 1})()"); time.sleep(2)
if not a.submit:
    print("RESULT: DRY"); sys.exit(0)
c.run_js(m, "(()=>{const b=[...document.querySelectorAll('div[role=button]')].filter(b=>b.offsetWidth>0).find(b=>b.innerText.trim()=='페이지 만들기');b.click();return 1})()")
time.sleep(20)
t = c.page_text(m)
if "올바르지 않습니다" in t:
    print("RESULT: FAIL 페이지 이름 거절(새 계정이면 며칠 뒤)"); sys.exit(1)
print(c.run_js(m, "location.href")); print("RESULT: OK")
