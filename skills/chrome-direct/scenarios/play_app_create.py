"""Usage: play_app_create.py --name "오늘의 눈썰미" [--dev 8396615316670096970] [--submit]

Play Console 새 앱 만들기(이름·기본언어 ko-KR·앱/무료·선언 체크박스). 멱등: 같은 이름 앱이 목록에 있으면 EXISTS.
--submit 없으면 dry-run(계정 확인 상태와 만들기 가능 여부만 보고).
Pre: Profile 1 = remin1994 로그인. 화면 조작인 이유: Play Console 앱 생성은 공개 API 없음.
Gotcha: Angular라 c.shot으로 앞에 띄운 뒤 읽는다. 앱 목록의 '앱 만들기' 버튼은 disabled가 아니어도 본인 확인
        미완료면 클릭이 무반응이고 "새 앱을 만들려면 계정 확인을 완료하세요."(lock) 문구가 뜬다. /app/create URL은 home으로 리다이렉트.
        (2026-10-23 개인 계정 kangraemin: 본인 확인·Android 기기 확인·전화번호 인증 모두 '조치 필요' → 막힘)
RESULT: EXISTS | BLOCKED_VERIFICATION | CREATED | DRY_RUN_READY | UNKNOWN
(만들기 이후 스토어 등록정보·앱 콘텐츠 입력 단계는 계정 확인이 끝난 뒤 이 스크립트에 이어 붙일 것 - 현재 미검증)
"""
import os
import sys
import tempfile
import time

from _common import c, js, parser, tab

ap = parser("Play Console create app", submit=True)
ap.add_argument("--name", required=True)
ap.add_argument("--package", help="패키지 이름(예: com.oguriworks.threadsunfollow). 새 콘솔은 만들기 화면에서 받는다. 빼면 버튼이 꺼진 채라 안 만들어진다")
ap.add_argument("--dev", default="8396615316670096970")
a = ap.parse_args()
png = os.path.join(tempfile.gettempdir(), "play_app_create.png")

with tab(f"https://play.google.com/console/u/0/developers/{a.dev}/app-list", a) as tid:
    c.shot(tid, png)
    time.sleep(10)
    c.shot(tid, png)
    # 홈 목록은 최근 본 앱 10개만 보인다(12/07 과학기록이 11번째라 EXISTS를 놓치고 중복 생성 시도). 검색창으로 거른다
    q = a.package or a.name
    try:
        c.fill(tid, "input[aria-label='검색']", q)
        js(tid, "const i=document.querySelector(\"input[aria-label='검색']\"); i.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',keyCode:13,bubbles:true})); return 1")
        time.sleep(5); c.shot(tid, png)
    except Exception as e:
        print("SEARCH_FAIL", e)
    txt = js(tid, "return document.body.innerText")
    if a.name in txt or (a.package and a.package in txt):
        print("RESULT: EXISTS")
        sys.exit(0)
    if "새 앱을 만들려면 계정 확인을 완료하세요" in txt:
        print("RESULT: BLOCKED_VERIFICATION")
        sys.exit(2)
    if not a.submit:
        print("RESULT: DRY_RUN_READY")
        sys.exit(0)
    # 목록의 '앱 만들기'는 button이 아니라 console-button 안의 span. 리프를 눌러야 /create-new-app 으로 간다
    js(tid, "[...document.querySelectorAll('*')].filter(b=>b.children.length<3&&b.innerText&&b.innerText.trim()=='앱 만들기').forEach(x=>x.click());return 1")
    time.sleep(5)
    c.shot(tid, png)
    if "앱 세부정보" not in js(tid, "return document.body.innerText"):
        print("RESULT: UNKNOWN (create form not reached)"); sys.exit(1)
    c.fill(tid, "input[aria-label='앱 이름']", a.name)
    if a.package:
        c.fill(tid, "input[aria-label='App package name']", a.package)
    time.sleep(1)
    # 기본 언어 ko-KR (드롭다운은 overlay 목록)
    js(tid, "const d=[...document.querySelectorAll('*')].filter(e=>e.children.length<3&&/en-US/.test(e.innerText||'')&&(e.innerText||'').length<40); d.forEach(x=>x.click()); return d.length")
    time.sleep(2)
    print("LANG", js(tid, "const o=[...document.querySelectorAll('*')].filter(e=>e.children.length<2&&/^한국어/.test((e.innerText||'').trim())); o.forEach(x=>x.click()); return o.map(x=>x.innerText).join('|')"))
    time.sleep(1)
    # 앱·무료 라디오(보이는 것만)
    print("RADIO", js(tid, "const r=[...document.querySelectorAll('material-radio')].filter(m=>m.offsetParent); const pick=t=>{const m=r.find(m=>m.innerText.trim()==t); if(m){(m.querySelector('input')||m).click(); return 1} return 0}; return [pick('앱'),pick('무료')].join()"))
    time.sleep(1)
    # 라디오(앱/무료)는 기본값. 선언 체크박스 둘
    js(tid, "document.querySelectorAll('input[type=checkbox]').forEach(x=>{if(!x.checked)x.click()}); return 1")
    time.sleep(1)
    c.shot(tid, png)
    print(js(tid, "return document.body.innerText.slice(document.body.innerText.indexOf('앱 세부정보'),+700)"))
    js(tid, "const b=[...document.querySelectorAll('*')].filter(b=>b.children.length<3&&b.innerText&&b.innerText.trim()=='앱 만들기').pop();b.click();return 1")
    time.sleep(8)
    c.shot(tid, png)
    print(js(tid, "return location.href"))
    print("RESULT: SUBMITTED")
