#!/usr/bin/env python3
"""틱톡 후보 찾기. discover <슬러그...>: 목록 쪽 영상 링크. check <링크...>: 다운로드 허용(0=켜짐)·조회수·화질.
trend <슬러그...>: 같은 소리·해시태그를 여러 계정이 쓴 유행 밈 묶음(모음·순위 소재). trend --hot [KR US JP]: 오늘 뜨는 해시태그.
(tiktok.com/tag/*·계정 페이지는 비로그인 headless에서 보안문자·빈 목록이라 discover 슬러그로 모은다, 12/11 실측)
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
def parse_n(t):
    m = re.match(r'^([\d.]+)\s*([KMB]?)$', (t or '').strip().replace(',', ''))
    return int(float(m.group(1)) * {'': 1, 'K': 1e3, 'M': 1e6, 'B': 1e9}[m.group(2)]) if m else 0
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'  # 기본 headless UA면 크리에이티브 센터가 빈 화면(12/11)
def hot(regions=('KR', 'US', 'JP')):
    """틱톡 크리에이티브 센터 '지금 뜨는 해시태그'(매일 바뀜). 비로그인은 나라마다 상위 3개만 보인다(12/11 실측) → [(태그, 나라, 게시물 수)]."""
    from playwright.sync_api import sync_playwright
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        for rg in regions:
            pg = b.new_context(locale='en-US', user_agent=UA).new_page()  # 같은 쪽에서 region만 바꾸면 처음 나라 목록이 그대로 남는다
            pg.goto(f'https://ads.tiktok.com/business/creativecenter/inspiration/popular/hashtag/pc/en?region={rg}', wait_until='domcontentloaded', timeout=60000)
            txt = ''
            for _ in range(20):
                pg.wait_for_timeout(1500); txt = pg.evaluate("()=>document.body ? document.body.innerText : ''")
                if 'Posts' in txt: break
            out += [(m.group(1).strip(), rg, m.group(2)) for m in re.finditer(r'\n#\s*([^\n]+)\n(?:[^\n]+\n){0,3}?([\d.]+[KMB]?)\nPosts', txt)]
        b.close()
    return out
def trend(args):
    """같은 소리·해시태그를 쓰는 서로 다른 계정 영상을 묶는다(유행 밈 모음 찾기, 12/11 hYIJFP60Y10 월드컵 스쿼드).
    trend <discover 슬러그...> [--top 14] [--min 2]: 슬러그마다 목록 → 좋아요 많은 순 top개 yt-dlp -J(소리·태그) → 계정 min개 이상 같은 묶음만 출력.
    trend --hot [KR US JP]: 오늘 뜨는 해시태그만 출력."""
    if args and args[0] == '--hot':
        for t, rg, n in hot(tuple(args[1:]) or ('KR', 'US', 'JP')): print(t, rg, n)
        return
    top = int(args[args.index('--top') + 1]) if '--top' in args else 14
    mn = int(args[args.index('--min') + 1]) if '--min' in args else 2
    slugs = [a for i, a in enumerate(args) if not a.startswith('--') and (i == 0 or args[i - 1] not in ('--top', '--min'))]
    from playwright.sync_api import sync_playwright
    cards = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True); pg = b.new_context(locale='en-US').new_page()
        for k in slugs:
            pg.goto(f'https://www.tiktok.com/discover/{k.lstrip("#")}?lang=en', wait_until='domcontentloaded', timeout=45000); pg.wait_for_timeout(6000)
            if pg.title().startswith('Explore'): print('##', k, '없는 주제'); continue
            js = "()=>[...document.querySelectorAll('a[href*=\"/video/\"]')].map(a=>[a.href.split('?')[0],(a.innerText||'').trim().split(String.fromCharCode(10))[0],a.title||(a.querySelector('img')||{}).alt||''])"
            for h, n, alt in pg.evaluate(js):
                cards.setdefault(h, {'url': h, 'likes': parse_n(n), 'alt': alt, 'slug': k})
            time.sleep(3)
        b.close()
    rows = sorted(cards.values(), key=lambda c: -c['likes'])[:top]
    junk = {'fyp', 'foryou', 'foryoupage', 'viral', 'fy', 'parati', 'xyzbca', 'trending', 'fypシ'}
    for c in rows:
        r = subprocess.run(['yt-dlp', '--no-update', '-q', '--no-warnings', '-J', c['url']], capture_output=True, text=True).stdout
        d = json.loads(r) if r else {}
        c['user'] = c['url'].split('/@')[1].split('/')[0]
        c['views'] = d.get('view_count'); c['dur'] = d.get('duration')
        c['sound'] = f"{d.get('track')} / {d.get('artist')}" if d.get('track') else ''
        c['tags'] = sorted({t.lower() for t in re.findall(r'#(\w+)', d.get('description') or c['alt'])} - junk)
        time.sleep(1.5)
    groups = {}
    for c in rows:
        s = c['sound'].lower()
        if c['sound'] and 'original sound' not in s and 'оригинальный' not in s and 'son original' not in s and 'sonido original' not in s:
            groups.setdefault('소리: ' + c['sound'], []).append(c)
        for t in c['tags']: groups.setdefault('#' + t, []).append(c)
    shown = 0
    for k, cs in sorted(groups.items(), key=lambda kv: -len({c['user'] for c in kv[1]})):
        users = {c['user'] for c in cs}
        if len(users) < mn: continue
        shown += 1
        print(f'## {k} — 계정 {len(users)}개, 영상 {len(cs)}개')
        for c in sorted(cs, key=lambda c: -(c['views'] or 0)): print(' ', c['url'], c['user'], c['views'], f"{c['dur']}s", c['alt'][:90].replace('\n', ' '))
    if not shown: print('계정 2개 이상 같은 소리·태그 묶음 없음')
def check(urls):
    for u in urls:
        m = None
        for _ in range(3):
            html = subprocess.run(['curl', '-s', '-m', '25', '-A', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36', u], capture_output=True, text=True).stdout
            m = re.search(r'"downloadSetting":(\d+)', html)
            if m: break
            time.sleep(5)
        r = subprocess.run(['yt-dlp', '--no-update', '-q', '--no-warnings', '-J', u], capture_output=True, text=True).stdout
        d = json.loads(r) if r else {}
        print(u, 'dl=' + (m.group(1) if m else '못읽음'), d.get('view_count'), f"{d.get('duration')}s", max([f.get('height') or 0 for f in d.get('formats', [])] or [0]), (d.get('description') or '')[:90].replace('\n', ' '))
        time.sleep(2)
if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] not in ('discover', 'check', 'trend'): sys.exit(__doc__)
    {'discover': discover, 'check': check, 'trend': trend}[sys.argv[1]](sys.argv[2:])