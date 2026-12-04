#!/usr/bin/env python3
"""틱톡 후보 찾기. discover <슬러그...>: 목록 쪽 영상 링크. check <링크...>: 다운로드 허용(0=켜짐)·조회수·화질.
소수만 확인한다. 한꺼번에 많이 돌리면 허용 값이 빈칸으로 나온다."""
import json, re, subprocess, sys, time
def discover(slugs):
    from playwright.sync_api import sync_playwright
    seen = set()
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True); pg = b.new_context(locale='en-US').new_page()
        for k in slugs:
            pg.goto(f'https://www.tiktok.com/discover/{k}?lang=en', wait_until='domcontentloaded', timeout=45000); pg.wait_for_timeout(6000)
            title = pg.title()
            if title.startswith('Explore'): print('##', k, '없는 주제(추천 목록으로 넘어감)'); continue
            print('##', k, title)
            for h, alt in pg.evaluate("()=>[...document.querySelectorAll('a[href*=\"/video/\"]')].map(a=>[a.href.split('?')[0],a.title||(a.querySelector('img')||{}).alt||''])"):
                if h not in seen: seen.add(h); print(h, '|', alt[:160])
        b.close()
def check(urls):
    for u in urls:
        m = None
        for _ in range(3):
            html = subprocess.run(['curl', '-s', '-m', '25', '-A', 'Mozilla/5.0', u], capture_output=True, text=True).stdout
            m = re.search(r'"downloadSetting":(\d+)', html)
            if m: break
            time.sleep(5)
        r = subprocess.run(['yt-dlp', '--no-update', '-q', '--no-warnings', '-J', u], capture_output=True, text=True).stdout
        d = json.loads(r) if r else {}
        print(u, 'dl=' + (m.group(1) if m else '못읽음'), d.get('view_count'), f"{d.get('duration')}s", max([f.get('height') or 0 for f in d.get('formats', [])] or [0]), (d.get('description') or '')[:90].replace('\n', ' '))
        time.sleep(2)
if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] not in ('discover', 'check'): sys.exit(__doc__)
    {'discover': discover, 'check': check}[sys.argv[1]](sys.argv[2:])
