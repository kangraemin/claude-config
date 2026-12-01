"""Naver Form (form.naver.com/response/...) read-only: dump question titles/text of page 1, no fill, no submit.

usage: python3 naver_form_read.py <url> [--out f.txt] [--pages N]
Prints the visible form text. --pages N presses '다음' up to N-1 times (no input) to read later pages;
stops if a required field blocks. Never presses 제출.
"""
import sys
from pathlib import Path

from _common import emit, parser, poll, run, tab
from _common import js

ap = parser(__doc__.splitlines()[0])
ap.add_argument("url")
ap.add_argument("--out")
ap.add_argument("--pages", type=int, default=1)
args = ap.parse_args()


def main():
    with tab(args.url, args) as tid:
        poll(tid, "return document.querySelectorAll('.nsv_survey_item').length>0||/설문|마감|참여/.test(document.body.innerText)", 30)
        import time
        txt = js(tid, "return document.body.innerText")
        for i in range(args.pages - 1):
            ok = js(tid, "const b=[...document.querySelectorAll('button')].find(b=>b.innerText.trim()==='다음'&&b.getBoundingClientRect().width>0);if(!b)return 0;b.click();return 1")
            if not ok:
                break
            time.sleep(3)
            nxt = js(tid, "return document.body.innerText")
            if nxt == txt.split("\n=== PAGE")[-1]:
                break
            txt += f"\n=== PAGE {i + 2} ===\n" + nxt
        if args.out:
            Path(args.out).write_text(txt)
        print(txt)
        return emit({"chars": len(txt)}, "OK")


run(main, args, f"네이버 폼 {args.url} 첫 쪽 질문 텍스트만 읽기(입력·제출 금지)")
