#!/usr/bin/env python3
"""[읽기] 서치콘솔 '페이지 색인 생성' 보고서: 색인 안 된 이유·쪽수와 이유별 예시 주소. (API에 없는 값이라 화면을 읽는다)

  gsc_index_report.py https://oguriworks.com/ [--match 중복] [--max-reasons 3]
--match 를 주면 그 글자가 든 이유만 열어 예시 주소를 읽는다. 없으면 이유 표만 읽는다.
"""
import json, time, urllib.parse as u
from _common import Blocked, emit, parser, run, tab
import chromectl as c

ap = parser(__doc__)
ap.add_argument('site')
ap.add_argument('--match', action='append', default=[])
ap.add_argument('--max-reasons', type=int, default=4)
a = ap.parse_args()
Q = 'authuser=remin1994%40gmail.com&resource_id=' + u.quote(a.site, safe='')
URL = 'https://search.google.com/search-console/index?' + Q
ROWS = "return [...document.querySelectorAll('table tr')].map(r=>r.innerText.replace(/\\s+/g,' ').trim()).filter(Boolean)"


def settle(t, js, n=15):
    last = None
    for _ in range(n):
        time.sleep(3)
        v = c.js_json(t, js)
        if v and v == last:
            return v
        last = v
    return last or []


def main():
    with tab(URL, a) as t:
        c.google_relogin(t)
        rows = settle(t, ROWS)
        href = c.js_json(t, 'return location.href')
        if 'not-verified' in href:
            raise Blocked('속성 권한 없음 ' + href)
        out = {'site': a.site, 'rows': rows, 'text': c.page_text(t)[:1500], 'examples': {}}
        hits = [r for r in rows if any(m in r for m in a.match)][:a.max_reasons]
        for r in hits:
            c.goto(t, URL); settle(t, ROWS)
            c.js_json(t, f"const e=[...document.querySelectorAll('table tr')].find(x=>x.innerText.replace(/\\s+/g,' ').trim()==={json.dumps(r)});e&&e.click();return 1")
            time.sleep(4)
            ex = settle(t, ROWS)
            out['examples'][r] = [x for x in ex if 'http' in x][:30]
            out.setdefault('drill', []).append(c.js_json(t, 'return location.href'))
        emit(out, 'OK', f'reasons={len(rows)} opened={len(hits)}')


run(main, a, 'READ ONLY')
