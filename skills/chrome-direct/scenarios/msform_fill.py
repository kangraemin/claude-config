#!/usr/bin/env python3
"""[제출] Microsoft Forms(forms.cloud.microsoft / forms.office.com) 채우기 → (--submit 일 때만) 제출. 기본 dry-run: 모든 쪽을 채우며 넘기고 마지막 '제출'은 안 누름.

answers.json = {"질문 제목 앞부분": 값}. 제목 맨 앞 MS 번호('3.')와 공백을 빼고 startswith로 맞춘다.
값: 글자 / 선택지 글자(화면 글자 또는 aria-label, 예 "대한민국"·"동의함") / null 이면 비움.
개인정보는 {name} {phone} {email} {birth_yymmdd} {birth_iso} 자리표시자로만 쓴다(--info md에서 채움, 출력 안 함).
  msform_fill.py <url> answers.json [--info ~/Documents/oguri-works/개인정보.md]               # dry-run
  msform_fill.py <url> answers.json --submit --contest-id <id> --proof x.png                 # 제출
--contest-id: 잠금 폴더 _radar/jobs/<id>.submit.lock 안 FORM_SENT.txt가 있으면 막고, 제출 뒤 쓴다(메일+폼 두 단계 공모전용, 12/05 한중일 사진 공모전).
익명 폼(로그인 없음) 기준. 필수 칸이 안 채워지면 다음 쪽으로 못 넘어가므로 그때 멈춘다.
"""
import json, re, time
from datetime import datetime
from pathlib import Path

from _common import Blocked, JOBS, emit, expand, js, parser, personal_info_md, run, tab
import chromectl as c

ap = parser(__doc__, submit=True)
ap.add_argument("url")
ap.add_argument("answers")
ap.add_argument("--info", default="~/Documents/oguri-works/개인정보.md")
ap.add_argument("--proof", help="제출 완료 화면 .png")
a = ap.parse_args()

NORM = "const N=s=>(s||'').replace(/^\\s*\\d+\\.\\s*/,'').replace(/\\s+/g,'').replace(/[\\u200b\\ufeff]/g,'');"

def page_items(tid):
    return js(tid, NORM + r"""
return [...document.querySelectorAll('[data-automation-id="questionItem"]')].map((q,i)=>{
  const t=(q.querySelector('[data-automation-id="questionTitle"]')||q).innerText;
  const ins=[...q.querySelectorAll('input,textarea')];
  const kind=ins.some(x=>x.type==='radio')?'choice':ins.some(x=>x.type==='checkbox')?'check':ins.length?'text':'none';
  return {i, title:t.replace(/\s+/g,' ').slice(0,80), norm:N(t), kind, required:!!q.querySelector('[aria-required=true],[required],[aria-label="필수"],[aria-label="Required"],[data-automation-id="requiredStar"]'),
          options: ins.filter(x=>x.type==='radio'||x.type==='checkbox').map(x=>({aria:x.getAttribute('aria-label')||x.value||'', text:(x.closest('label')||x.parentElement.parentElement).innerText.trim()}))};
});""")

def set_text(tid, i, value):
    return js(tid, r"""
const q=[...document.querySelectorAll('[data-automation-id="questionItem"]')][%d];
const el=q.querySelector('textarea,input[type=text],input:not([type])');
if(!el) return 'noinput';
const proto=el.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;
el.focus(); Object.getOwnPropertyDescriptor(proto,'value').set.call(el,%s);
el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true})); el.blur();
return el.value===%s?'filled':'mismatch';""" % (i, json.dumps(value), json.dumps(value)))

def set_choice(tid, i, value):
    return js(tid, r"""
const q=[...document.querySelectorAll('[data-automation-id="questionItem"]')][%d];
const want=%s.replace(/\s+/g,'');
const ins=[...q.querySelectorAll('input[type=radio],input[type=checkbox]')];
const hit=ins.find(x=>{const l=((x.closest('label')||x.parentElement.parentElement).innerText||'').replace(/\s+/g,'');const ar=(x.getAttribute('aria-label')||x.value||'').replace(/\s+/g,'');return l===want||ar===want;});
if(!hit) return 'nooption';
if(!hit.checked) hit.click();
return hit.checked?'filled':'notchecked';""" % (i, json.dumps(value)))

def norm(s):  # 답 키는 MS 번호가 없으니 공백만 뺀다('1. 출품 기준' 같은 원문 번호는 남김)
    return re.sub(r"\s+", "", s or "")

def buttons(tid):
    return js(tid, "return [...document.querySelectorAll('button')].filter(b=>b.offsetParent).map(b=>b.innerText.trim()).filter(Boolean)")

def press(tid, labels):
    return js(tid, "const L=%s;const b=[...document.querySelectorAll('button')].find(b=>b.offsetParent&&L.includes(b.innerText.trim()));if(!b)return false;b.click();return true" % json.dumps(labels))

def self_fill(tid, page, items, answers, used, report):
    for it in items:
        key = next((k for k in sorted(answers, key=len, reverse=True) if it["norm"].startswith(k)), None)
        if key is None or answers[key] is None:
            report.append({"page": page, "title": it["title"][:40], "status": "skip" if not it["required"] else "REQUIRED_NO_ANSWER"})
            continue
        used.add(key)
        st = set_text(tid, it["i"], answers[key]) if it["kind"] == "text" else set_choice(tid, it["i"], answers[key])
        report.append({"page": page, "title": it["title"][:40], "status": st, "len": len(answers[key])})


def main():
    info = personal_info_md(a.info)
    if info.get("birth_iso"):
        info["birth_yymmdd"] = info["birth_iso"][2:].replace("-", "/")
    raw = json.loads(Path(a.answers).read_text())
    answers = {norm(k): (expand(v, info) if v is not None else None) for k, v in raw.items()}
    used, report = set(), []
    lock = None
    if a.submit and a.contest_id:
        lock = JOBS / f"{a.contest_id}.submit.lock"
        lock.mkdir(exist_ok=True)
        if (lock / "FORM_SENT.txt").exists():
            raise Blocked(f"ALREADY_FORM_SENT {lock}/FORM_SENT.txt")
    with tab(a.url, a) as tid:
        time.sleep(5)
        for page in range(1, 15):
            items = page_items(tid)
            if not items:
                time.sleep(3); items = page_items(tid)
            seen = set()
            for _pass in range(4):  # '예'를 고르면 나타나는 조건부 질문(12/05 AI 제작 과정 칸)까지 다시 읽어 채움
                todo = [it for it in items if it["norm"] not in seen]
                if not todo:
                    break
                self_fill(tid, page, todo, answers, used, report)
                seen |= {it["norm"] for it in todo}
                time.sleep(1); items = page_items(tid)
            bad = [r for r in report if r["page"] == page and r["status"] not in ("filled", "skip")]
            if bad:
                raise RuntimeError(f"{page}쪽 채우기 실패: {bad}")
            time.sleep(1)
            bs = buttons(tid)
            if any(b in bs for b in ("다음", "Next")):
                before = [x["norm"] for x in items]
                press(tid, ["다음", "Next"]); time.sleep(3)
                if [x["norm"] for x in page_items(tid)] == before:
                    raise RuntimeError(f"{page}쪽에서 다음으로 안 넘어감(필수 칸 확인): {js(tid, 'return document.body.innerText.slice(-600)')}")
                continue
            if not any(b in bs for b in ("제출", "Submit")):
                raise RuntimeError(f"제출 버튼 없음: {bs}")
            unused = [k for k in answers if k not in used and answers[k] is not None]
            if unused:
                raise RuntimeError(f"폼에서 못 찾은 답 {unused}")
            if not a.submit:
                emit({"pages": page, "report": report}, "DRYRUN", "제출 안 누름")
                return
            press(tid, ["제출", "Submit"])
            done = None
            for _ in range(20):
                time.sleep(1.5)
                t = js(tid, "return document.body.innerText")
                if re.search(r"응답이 제출|제출되었습니다|response was submitted|감사합니다", t) and not any(b in buttons(tid) for b in ("제출", "Submit")):
                    done = t[:300]; break
            if not done:
                raise RuntimeError("제출 뒤 완료 화면을 못 봄 — 다시 내지 말고 화면 확인")
            if lock:
                (lock / "FORM_SENT.txt").write_text(f"{datetime.now():%Y-%m-%dT%H:%M:%S%z} {a.url}\n")
            if a.proof:
                c.shot(tid, a.proof)
            emit({"pages": page, "report": report, "done": done, "proof": a.proof, "at": datetime.now().astimezone().isoformat(timespec="seconds")}, "SUBMITTED", a.contest_id or "")
            return
        raise RuntimeError("쪽이 너무 많음")

run(main, a, "Microsoft Forms 채우기")
