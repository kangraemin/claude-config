#!/usr/bin/env python3
"""채널별 틱톡 인기 후보를 매일 모은다(모델 호출 없음).

쓰는 법: python3 tiktok_daily.py [--date 2026-12-08] [--n 10] [--max-pages 60] [--only 채널키,...] [--no-catalog]
흐름: 채널마다 discover 슬러그 페이지를 열어 영상 카드(링크·계정·조회수)를 모은다 → 조회수 순 상위 N개만
      check(다운로드 허용 downloadSetting·길이·설명) → 0이면 '쓸 수 있음' → clip_catalog.py add 로 목록에 남김.
결과: <쇼츠 레포>/trend/<날짜>/tiktok/index.json, index.md (커밋 안 함)
제외: clips/catalog.csv 에서 used_in 있는 링크, trend/seen.json 의 id, trend/tiktok_seen.json(전에 확인한 링크).
보안문자가 뜨면 그 슬러그만 건너뛴다. 슬러그 사이 쉬고, 하루 discover 페이지 수 상한(--max-pages)을 둔다.
"""
import argparse, csv, datetime as dt, json, random, re, subprocess, sys, time
from pathlib import Path
from urllib.parse import quote

REPO = Path('/Users/ram/programming/vibecoding/쇼츠')
SK = Path(__file__).resolve().parent

# 채널 키: (이름, 카탈로그 kind, 주제 설명, 슬러그 목록). 슬러그는 그 나라 말 위주, 띄어쓰기는 하이픈.
CHANNELS = {
    'useumbaedal': ('웃음배달 (해외 웃긴 영상)', 'funny', ['funny-fails', 'funny-moments', 'drunk-funny', 'prank', 'awkward-moments', 'funny-kids', 'funny-dad',
        '酔っ払い', '面白い動画', 'ドッキリ', '爆笑', '搞笑', '搞笑视频', '整蛊', '웃긴영상', '몰카', '술취한']),
    'nollam': ('놀람민국 (국뽕·한국에 놀란 외국인)', 'patriot', ['korea-reaction', 'korean-food-reaction', 'foreigners-in-korea', 'first-time-in-korea', 'korea-vs-america', 'korean-technology',
        '韓国-反応', '韓国旅行', '韓国グルメ', '韩国-反应', '韩国美食', '외국인반응', '한국-외국인', '한국-놀란', '국뽕',
        'korea', 'seoul', 'korean-food', 'korean-culture', 'living-in-korea', 'korean-street-food', '韓国', '韩国']),
    'viralinasia': ('Viral in Asia (한·일·중 바이럴)', 'viral', ['viral-korea', 'viral-japan', 'viral-china', 'asian-viral', 'japan-funny', 'china-funny',
        '日本-バズってる', 'バズり', '日本-面白い', '中国-爆火', '抖音-爆款', '热门', '韩国-화제', '한국-화제', '화제의-영상',
        '아기',  # 12/13 육아·육아일상·부부·신혼부부·아빠와-딸도 열어 봤지만 100만 넘는 영상이 0개라 뺐다(한국 가족 영상은 daily_trend fam이 맡는다)
        'china', 'chinese-funny', 'japan', 'asia', 'thailand-funny', 'chinese-tiktok', '中国', '抖音']),
    'tinywild': ('Tiny Wild Ones (동물)', 'animal', ['cute-animals', 'funny-animals', 'animal-rescue', 'baby-animals', 'wild-animals', 'cat-funny', 'dog-funny',
        '猫-面白い', '犬-面白い', '動物-かわいい', '猫', '萌宠', '动物-搞笑', '猫咪', '고양이-웃긴', '강아지', '동물-귀여운']),
    'idol': ('Idol Unscripted (K팝)', 'kpop', ['kpop', 'kpop-funny', 'kpop-idol', 'kpop-moments', 'idol-reaction', 'kpop-fancam', 'kpop-behind',
        'アイドル-面白い', 'K-POP-日本', '韩国爱豆', '아이돌', '아이돌-웃긴', '아이돌-직캠', '케이팝']),
    'jp': ('일본 채널 (일본어 쇼츠)', 'jp', ['日本-おもしろ', '面白い', '笑える', 'ほっこり', 'おもしろ動画', '酔っぱらい', '猫-おもしろ', '赤ちゃん-面白い', '子供-おもしろ',
        '日本-おもしろ-海外', '日本-反応', 'ハプニング', '動物-おもしろ',
        'おもしろ', '日本', 'japanese', 'japanese-funny', 'tokyo', 'japan-life', 'お笑い', 'ネタ', '猫動画', '犬動画']),
    'mwobom': ('요즘 뭐봄 (감동)', 'touching', ['heartwarming', 'wholesome', 'emotional', 'touching-moments', 'kindness',
        '感動', '泣ける', '感動-動画', '感人', '暖心', '泪目', '감동', '감동-영상', '눈물', '훈훈']),
    # 12/09 한국어 동물 채널 오늘의 동물(@oneuldongmul): 동물 순위·웃긴 동물·감동
    'animalkr': ('오늘의 동물 (한국어 동물)', 'animalkr', ['강아지', '고양이', '동물-웃긴', '동물-감동', '댕댕이', '냥이', '반려견', '반려묘', '동물-귀여운',
        'funny-animals', 'cute-animals', 'animal-rescue', 'funny-dog', 'funny-cat', '萌宠', '猫-面白い']),
    # 12/09 일본어 동물 채널 きょうのどうぶつ(@kyou-no-doubutsu): 동물 순위·おもしろ動物·感動
    'animaljp': ('きょうのどうぶつ (일본어 동물)', 'animaljp', ['犬-面白い', '猫-面白い', '動物-かわいい', '動物-おもしろ', '動物-感動', '癒し-動物', '柴犬', '猫動画', '犬動画', 'ペット',
        'funny-animals', 'cute-animals', 'animal-rescue', 'funny-dog', 'funny-cat']),
    # 12/12 스페인어(중남미) 동물 채널 Hola Perrito!(@HolaPerrito-o3y): 웃긴 개·감동·구조
    'animales': ('Hola Perrito! (스페인어 동물)', 'animales', ['perros-graciosos', 'animales-graciosos', 'perritos', 'gatos-graciosos', 'mascotas', 'rescate-animal', 'perro',
        'funny-animals', 'cute-animals', 'animal-rescue', 'funny-dog', 'funny-cat']),
}

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'  # 'Mozilla/5.0'만 보내면 WAF 페이지(1.4KB)가 와 허용 값을 못 읽는다(12/08)

# 내용 주제(12/08 사용자 "왜 재회하는영상바께없냐"): 설명·제목 낱말로 먼저 가르고, 없으면 슬러그
TOPIC_RULES = [('재회', r'reunion|reunit|再会|重逢|团聚|재회|再見|再见'), ('고양이', r'\bcats?\b|kitten|猫|喵|고양이|냥'), ('강아지', r'\bdogs?\b|pupp|犬|狗|강아지|멍멍'),
    ('아기', r'\bbab(y|ies)\b|赤ちゃん|宝宝|婴儿|아기'), ('몰카', r'prank|ドッキリ|整蛊|몰카'), ('음식', r'\bfood\b|mukbang|グルメ|美食|먹방'), ('술', r'drunk|酔っ|醉|술취')]


def topic_of(c):
    t = f"{c.get('desc') or ''} {c.get('alt') or ''}".lower()
    for name, rx in TOPIC_RULES:
        if re.search(rx, t): return name
    return c['slug']


def cap_topics(rows):
    """쓸 수 있는 후보 중 한 주제가 절반을 넘으면 그 주제의 조회수 낮은 것부터 뺀다."""
    from collections import Counter
    u = [c for c in rows if c['usable']]
    while u:
        cnt = Counter(c['topic'] for c in u)
        if len(cnt) < 2: break
        s, m = cnt.most_common(1)[0]
        if m * 2 <= len(u): break
        d = min((c for c in u if c['topic'] == s), key=lambda c: c['views'] or 0)
        d['usable'] = False; d['capped'] = True; u.remove(d)

CAPTCHA_SEL = '#captcha_container, .captcha_verify_container, [class*="captcha"], iframe[src*="captcha"]'


def parse_views(t):
    t = (t or '').strip().replace(',', '')
    m = re.match(r'^([\d.]+)\s*([KMBkmb万萬]?)$', t)
    if not m: return 0
    mul = {'': 1, 'K': 1e3, 'M': 1e6, 'B': 1e9, '万': 1e4, '萬': 1e4}[m.group(2).upper() if m.group(2).isascii() else m.group(2)]
    return int(float(m.group(1)) * mul)


def used_links():
    s = set()
    cat = REPO / 'clips/catalog.csv'
    if cat.exists():
        for r in csv.DictReader(cat.open(encoding='utf-8')):
            if (r.get('used_in') or '').strip(): s.add(r['url'])
    return s


def vid(u):
    m = re.search(r'/video/(\d+)', u)
    return m.group(1) if m else u


def check(u):
    """다운로드 허용(0=켜짐)·조회수·길이·설명. 못 읽으면 dl=None."""
    m = None
    for _ in range(4):
        html = subprocess.run(['curl', '-s', '-m', '25', '-A', UA, u], capture_output=True, text=True).stdout
        m = re.search(r'"downloadSetting":(\d+)', html)
        if m: break
        time.sleep(6)
    try:
        r = subprocess.run(['yt-dlp', '--no-update', '-q', '--no-warnings', '-J', u], capture_output=True, text=True, timeout=90).stdout
        d = json.loads(r) if r else {}
    except Exception:
        d = {}
    return {'dl': int(m.group(1)) if m else None, 'views': d.get('view_count'), 'dur': d.get('duration'),
            'desc': (d.get('description') or '').replace('\n', ' ')[:120]}


def discover(pw_page, slug):
    pw_page.goto(f'https://www.tiktok.com/discover/{quote(slug)}?lang=en', wait_until='domcontentloaded', timeout=45000)
    pw_page.wait_for_timeout(5000)
    if pw_page.query_selector(CAPTCHA_SEL) and not pw_page.query_selector('a[href*="/video/"]'):
        return 'captcha', []
    if '/discover/' not in pw_page.url:
        return 'nosuch', []  # 없는 주제는 /explore 로 넘어간다
    cards = pw_page.evaluate("""()=>[...document.querySelectorAll('a[href*="/video/"]')].map(a=>{
        const box=a.parentElement&&a.parentElement.parentElement; const txt=(box?box.innerText:'').trim().split('\\n').pop();
        return [a.href.split('?')[0], txt, a.title||(a.querySelector('img')||{}).alt||'']})""")
    return 'ok', cards


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=dt.date.today().isoformat())
    ap.add_argument('--n', type=int, default=10)
    ap.add_argument('--max-pages', type=int, default=70)
    ap.add_argument('--only', default='')
    ap.add_argument('--min-views', type=int, default=1_000_000)
    ap.add_argument('--no-catalog', action='store_true')
    o = ap.parse_args()
    out = REPO / 'trend' / o.date / 'tiktok'; out.mkdir(parents=True, exist_ok=True)
    seen_p = REPO / 'trend/tiktok_seen.json'
    seen_tt = set(json.loads(seen_p.read_text())) if seen_p.exists() else set()
    seen_yt = set()
    try: seen_yt = set(json.loads((REPO / 'trend/seen.json').read_text()))
    except Exception: pass
    used = used_links(); used_ids = {vid(u) for u in used}
    keys = [k for k in CHANNELS if not o.only or k in o.only.split(',')]
    from playwright.sync_api import sync_playwright
    pages = 0; claimed = set(); report = {}; skipped = []
    t0 = time.time()
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True); pg = b.new_context(locale='en-US').new_page()
        for k in keys:
            name, kind, slugs = CHANNELS[k]
            cand = {}
            per = max(1, o.max_pages // len(keys)); used_here = 0
            rot = dt.date.fromisoformat(o.date).toordinal() * per % len(slugs)  # 날마다 다른 슬러그부터
            for s in slugs[rot:] + slugs[:rot]:
                if pages >= o.max_pages or used_here >= per:
                    continue
                pages += 1; used_here += 1
                try: st, cards = discover(pg, s)
                except Exception as e: st, cards = 'error:' + str(e)[:40], []
                n_new = 0
                for u, v, alt in cards:
                    i = vid(u)
                    if i in used_ids or i in seen_yt or u in seen_tt or i in claimed or u in cand: continue
                    if 0 < parse_views(v) < o.min_views: continue  # 카드 조회수가 하한 미만이면 확인도 안 함
                    cand[u] = {'url': u, 'acct': (re.search(r'/(@[^/]+)/', u) or [0, ''])[1], 'views': parse_views(v), 'slug': s, 'alt': alt[:100]}
                    n_new += 1
                print(f'[{k}] {s}: {st} 카드 {len(cards)} 새 {n_new}', flush=True)
                if st != 'ok': skipped.append(f'{k}/{s}: {st}')
                time.sleep(random.uniform(6, 12))
            # 주제 고르게(12/08 사용자 "재회 영상밖에 없냐"): 한 슬러그가 상위 N의 절반을 넘지 않게 하고 모자라면 다른 슬러그로 채운다
            ranked = sorted(cand.values(), key=lambda c: -c['views']); cap = max(1, o.n // 2); cnt = {}; top = []
            for c in ranked:
                if cnt.get(c['slug'], 0) < cap: top.append(c); cnt[c['slug']] = cnt.get(c['slug'], 0) + 1
                if len(top) >= o.n: break
            for c in ranked:  # 슬러그가 너무 적어 모자라면 나머지로 채움
                if len(top) >= o.n: break
                if c not in top: top.append(c)
            for c in top: claimed.add(vid(c['url']))
            report[k] = {'name': name, 'kind': kind, 'candidates': len(cand), 'rows': top}
        b.close()
    for k, r in report.items():  # 확인은 브라우저 닫은 뒤
        for c in r['rows']:
            ck = check(c['url']); c.update(ck)
            if ck['views']: c['views'] = ck['views']
            c['usable'] = ck['dl'] == 0 and (c['views'] or 0) >= o.min_views
            c['topic'] = topic_of(c)
            seen_tt.add(c['url'])
            print(f"  check {k} {c['url'].split('/video/')[1]} dl={ck['dl']} views={c['views']}", flush=True)
            time.sleep(2)
        r['rows'].sort(key=lambda c: -(c['views'] or 0))
        cap_topics(r['rows'])
    seen_p.write_text(json.dumps(sorted(seen_tt), ensure_ascii=False))
    # 목록에 남기기
    added = 0
    if not o.no_catalog:
        for k, r in report.items():
            for c in r['rows']:
                if not c['usable']: continue
                subprocess.run([sys.executable, str(SK / 'clip_catalog.py'), 'add', '--url', c['url'], '--kind', r['kind'], '--src', 'tiktok', '--who', c['acct'],
                    '--what', (c['desc'] or c['alt'] or c['slug'])[:100], '--topics', f"{k},{c['slug']}", '--why', f"틱톡 {c['slug']} 인기",
                    '--views', str(c['views'] or ''), '--dur', str(int(c['dur'] or 0) or ''), '--dl', 'yes', '--note', f'{o.date} tiktok_daily {k}'],
                    capture_output=True, text=True); added += 1
    (out / 'index.json').write_text(json.dumps({'date': o.date, 'pages': pages, 'skipped': skipped, 'channels': report}, ensure_ascii=False, indent=1))
    md = [f'# 틱톡 채널별 인기 후보 {o.date}', '', f'- 연 페이지 {pages}/{o.max_pages}', f'- 건너뜀 {len(skipped)}', f'- 목록에 남김 {added}', '']
    for k, r in report.items():
        ok = sum(1 for c in r['rows'] if c['usable'])
        md += [f"## {r['name']} ({k})", f"- 후보 {r['candidates']}개 중 상위 {len(r['rows'])}개 확인", f'- 쓸 수 있음 {ok}개', '',
               '| 링크 | 계정 | 조회수 | 길이 | 설명 | 다운로드 허용 |', '|---|---|---|---|---|---|']
        for c in r['rows']:
            dl = {0: '허용', None: '못읽음'}.get(c['dl'], '꺼짐') + (' (주제 상한으로 뺌)' if c.get('capped') else '') + ('' if (c['views'] or 0) >= o.min_views else ' (100만 미만)')
            md.append(f"| {c['url']} | {c['acct']} | {c['views'] or '-'} | {int(c['dur'] or 0)}s | {(c['desc'] or c['alt']).replace('|', '/')[:60]} | {dl} |")
        md.append('')
    if skipped: md += ['## 건너뜀', *[f'- {s}' for s in skipped], '']
    (out / 'index.md').write_text('\n'.join(md))
    print(f'끝 {time.time()-t0:.0f}s 페이지 {pages} 남김 {added}')


if __name__ == '__main__':
    main()
