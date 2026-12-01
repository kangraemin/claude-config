#!/usr/bin/env python3
"""Naver Form (로그인 불필요 폼) 입력·제출 — Playwright 헤드리스. 실제 키 입력이라 type=email 칸이 통과한다.
answers.json 형식은 naver_form_submit.py와 같다(q+text / q+choose, choose가 list면 복수선택, "etc"로 기타 직접입력, {name}·{phone_digits} 등 자리표시자). 개인 값은 출력하지 않는다.
기본 dry-run(제출 안 누름). --submit --marker f --outdir d: 제출 1회, 완료 문구 확인 후 d/done.png·done.txt.
잠금·이전 제출 확인은 호출자 몫이다(공모전이면 먼저 mkdir <id>.submit.lock). marker.pressed만 있고 marker가 없으면 재제출 금지.
연락처 칸은 숫자만 받는다 → {phone_digits}. 검증: 2026-11-03 KIND 뉴 슬로건 제출."""
import argparse, json, os, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _common import expand, personal_info
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("url"); ap.add_argument("answers"); ap.add_argument("--submit", action="store_true")
ap.add_argument("--marker"); ap.add_argument("--outdir", default="/tmp/naver-form-pw")
ap.add_argument("--info-md", help="다른 응모자 개인정보 md(예: 개인정보-김은미.md) — 이름·휴대폰·이메일 줄을 읽음")
a = ap.parse_args()
if a.submit and not a.marker:
    sys.exit("RESULT: FAIL --submit에는 --marker 필수")
if a.marker and (Path(a.marker).exists() or Path(a.marker + ".pressed").exists()):
    print(f"RESULT: BLOCKED 이미 눌렀거나 낸 기록 {a.marker}"); sys.exit(2)
items = json.load(open(a.answers))["items"]; info = personal_info()
if a.info_md:  # 2026-11-15 김은미 응모: 강래민 값 대신 그 사람 파일에서 읽는다
    _t = Path(a.info_md).expanduser().read_text()
    _ph = re.search(r"- 휴대폰:\s*(01\d-?\d{3,4}-?\d{4})", _t)[1]
    info = {"name": re.search(r"- 이름:\s*([가-힣]{2,4})", _t)[1], "phone": _ph,
            "phone_digits": re.sub(r"\D", "", _ph), "email": re.search(r"- 이메일:\s*(\S+@\S+)", _t)[1]}
out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
DONE = r"제출되었습니다|제출 완료|참여해 주셔서|참여해주셔서"
CHECKED = "l=>{const i=document.getElementById(l.htmlFor)||l.querySelector('input');if(i&&!i.inert)return i.checked;return l.getAttribute('aria-checked')==='true'}"


def visible_q(pg, rx):
    for i in pg.query_selector_all(".nsv_survey_item"):
        if i.is_visible() and any(re.match(rx, s.strip()) for s in i.inner_text().split("\n")):
            return i


with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_context(locale="ko-KR", viewport={"width": 1100, "height": 1400}).new_page()
    pg.goto(a.url, wait_until="networkidle"); time.sleep(1)
    if re.search(r"마감되었|마감된 설문|종료된 설문|종료되었|응답을 받지 않", pg.inner_text("body")):
        print("RESULT: BLOCKED 폼 마감"); sys.exit(2)
    left = list(items)
    for n in range(10):
        time.sleep(1); rest = []
        for it in left:
            q = visible_q(pg, it["q"])
            if not q:
                rest.append(it); continue
            if "dropdown" in it:  # 2026-11-15 무형유산 폼 '지원 구분' 드롭다운
                q.query_selector(".nsv_button_question_dropdown").click(); time.sleep(.5)
                o = next((x for x in q.query_selector_all(".nsv_button_question_dropdown_option") if re.search(it["dropdown"], x.inner_text().strip())), None)
                if not o:
                    sys.exit(f"RESULT: FAIL {it['q']} 드롭다운 선택지 없음 {it['dropdown']}")
                o.click(); time.sleep(.5)
                if not re.search(it["dropdown"], q.query_selector(".nsv_button_question_dropdown_text").inner_text().strip()):
                    sys.exit(f"RESULT: FAIL {it['q']} 드롭다운 선택 안 됨")
            elif "text" in it:
                v = expand(it["text"], info); e = q.query_selector("textarea,input"); e.click()
                e.type(v, delay=30) if e.get_attribute("type") == "email" else e.fill(v)
                if e.input_value() != v:
                    sys.exit(f"RESULT: FAIL {it['q']} 값 불일치(len {len(e.input_value())})")
            else:
                for rx in (it["choose"] if isinstance(it["choose"], list) else [it["choose"]]):  # 복수선택은 list
                    l = next((x for x in q.query_selector_all("label") if re.search(rx, x.inner_text().strip())), None)
                    if not l:
                        sys.exit(f"RESULT: FAIL {it['q']} 선택지 없음 {rx}")
                    if not l.evaluate(CHECKED):
                        l.click(); time.sleep(.3)
                    if not l.evaluate(CHECKED):
                        sys.exit(f"RESULT: FAIL {it['q']} 체크 안 됨 {rx}")
                if "etc" in it:  # '기타' 고른 뒤 나타나는 직접 입력칸
                    time.sleep(.5)
                    e = next((x for x in q.query_selector_all("textarea,input[type=text],input:not([type])") if x.is_visible()), None)
                    if not e or (e.fill(expand(it["etc"], info)) or e.input_value() != expand(it["etc"], info)):
                        sys.exit(f"RESULT: FAIL {it['q']} 기타 입력 실패")
        left = rest
        pg.screenshot(path=str(out / f"page{n}.png"), full_page=True)
        btn = lambda t: next((x for x in pg.query_selector_all("button") if x.is_visible() and x.inner_text().strip().startswith(t)), None)
        nxt = btn("다음")
        if not nxt:
            break
        before = pg.inner_text("body"); nxt.click(); time.sleep(2)
        if pg.inner_text("body").count("답변 필수입니다") and not left == items:
            sys.exit("RESULT: FAIL 다음 쪽으로 못 감(답변 필수)")
    if left:
        sys.exit(f"RESULT: FAIL 못 채운 칸 {[x['q'] for x in left]}")
    sub = btn("제출")
    if not sub:
        sys.exit("RESULT: FAIL 제출 버튼 없음")
    if not a.submit:
        print("RESULT: DRY_RUN 제출 안 누름"); b.close(); sys.exit(0)
    Path(a.marker + ".pressed").write_text(time.strftime("%F %T\n"))
    sub.click()
    try:
        pg.wait_for_function("t=>new RegExp(t).test(document.body.innerText)", arg=DONE, timeout=30000)
    except Exception as e:
        pg.screenshot(path=str(out / "after.png"), full_page=True)
        print("RESULT: UNCONFIRMED 다시 누르지 말고 확인", str(e)[:120]); sys.exit(3)
    Path(a.marker).write_text(time.strftime("%F %T SUBMITTED\n")); time.sleep(1)
    pg.screenshot(path=str(out / "done.png"), full_page=True)
    (out / "done.txt").write_text(pg.url + "\n" + pg.inner_text("body"))
    print("RESULT: SUBMITTED", time.strftime("%F %T")); b.close()
