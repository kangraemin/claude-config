#!/usr/bin/env python3
"""[읽기] Gmail 검색 → N번째 스레드를 열어 메일마다 '원본 보기'(view=om) 원문을 저장 (접수 확인·발송 증거용).

  gmail_original.py 'from:daukor7180@naver.com subject:접수' --open 1 --out-dir <폴더>
  gmail_original.py 'in:sent to:daukor7180@naver.com subject:달력' --open 1 --out-dir <폴더> --only-last

저장: <out-dir>/original_<legacy id>.html (Gmail 원본 페이지 그대로) + .txt (헤더 몇 줄 + 원문 MIME).
원문 MIME엔 첨부 base64가 들어 있다(개인정보 가능) — 커밋 여부는 호출한 쪽이 판단. 2026-11-18 우리말달력 접수 증거에서 처음 씀.
"""
import html
import json
import re
from pathlib import Path

from _common import ACCOUNT, emit, js, parser, poll, run, tab
from _gmail import open_row, search, search_url

ap = parser(__doc__)
ap.add_argument("query")
ap.add_argument("--account", default=ACCOUNT)
ap.add_argument("--open", type=int, default=1, metavar="N")
ap.add_argument("--out-dir", required=True)
ap.add_argument("--only-last", action="store_true", help="스레드의 마지막 메일만")
a = ap.parse_args()

IDS = r"""return [...document.querySelectorAll('[data-legacy-message-id]')].map(e => e.getAttribute('data-legacy-message-id'))
  .filter((v, i, arr) => v && arr.indexOf(v) === i)"""
IK = r"""window.__ik = null; const u0 = (location.pathname.match(/\/mail\/u\/\d+\//) || ['/mail/u/0/'])[0];
fetch(u0, {credentials: 'include'}).then(r => r.text()).then(t => { const m = t.match(/GLOBALS=\[[^\]]*?"\/mail\/u\/\d+",\d+,"([0-9a-f]+)"/);
  window.__ik = m ? m[1] : 'ERR no ik'; })
 .catch(e => window.__ik = 'ERR' + e); return 1"""
# ik(GLOBALS[9])는 페이지 JS 변수로 안 보여 첫 화면 HTML을 다시 받아 꺼낸다(11/18). ik 없으면 gmail_server_error=8464.
FETCH = r"""window.__om = null; const lid = %s; const u0 = (location.pathname.match(/\/mail\/u\/\d+\//) || ['/mail/u/0/'])[0];
const u = u0 + '?ik=' + %s + '&view=om&permmsgid=msg-f:' + BigInt('0x' + lid).toString();
fetch(u, {credentials: 'include'}).then(r => r.text()).then(t => window.__om = t).catch(e => window.__om = 'ERR' + e); return 1"""


def header(raw, name):
    m = re.search(r"^" + name + r":[ \t]*(.*(?:\n[ \t].*)*)", raw, re.M | re.I)
    if not m:
        return ""
    v = re.sub(r"\s+", " ", m.group(1)).strip()
    try:
        from email.header import decode_header, make_header
        return str(make_header(decode_header(v)))
    except Exception:
        return v


def main():
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    with tab(search_url(a.query, a.account), a) as tid:
        res = search(tid, a.query, a.account, 10)
        th = open_row(tid, a.open)
        ids = poll(tid, "const r = (() => {" + IDS + "})(); return r.length ? r : null", 20)
        if a.only_last:
            ids = ids[-1:]
        js(tid, IK)
        ik = poll(tid, "return window.__ik", 40)
        if ik.startswith("ERR"):
            raise RuntimeError(f"ik 못 찾음: {ik}")
        saved = []
        for lid in ids:
            js(tid, FETCH % (json.dumps(lid), json.dumps(ik)))
            page = poll(tid, "return window.__om", 40)
            if page.startswith("ERR") or "raw_message_text" not in page:
                raise RuntimeError(f"원본 받기 실패 {lid}: {page[:120]}")
            m = re.search(r'<pre[^>]*id="raw_message_text"[^>]*>(.*?)</pre>', page, re.S)
            raw = html.unescape(m.group(1)) if m else ""
            (out / f"original_{lid}.html").write_text(page)
            (out / f"original_{lid}.txt").write_text(raw)
            saved.append({"legacy_id": lid, "message_id": header(raw, "Message-ID"), "date": header(raw, "Date"),
                          "from": header(raw, "From"), "to": header(raw, "To"), "subject": header(raw, "Subject"),
                          "in_reply_to": header(raw, "In-Reply-To"),
                          "html": str(out / f"original_{lid}.html"), "txt": str(out / f"original_{lid}.txt")})
        emit({"query": a.query, "rows": len(res["rows"]), "thread": th.get("url"), "subject": th.get("subject"),
              "messages": saved}, "OK", f"{len(saved)} originals")


run(main, a, f"READ ONLY. Gmail ({a.account})에서 `{a.query}` 검색 결과 {a.open}번째 스레드의 메일마다 '원본 보기' 원문을 {a.out_dir}에 저장.")
