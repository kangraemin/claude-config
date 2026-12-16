#!/usr/bin/env python3
"""매일 조회수 잘 나온 쇼츠 10개를 모은다(모델 호출 없음).

쓰는 법: python3 daily_trend.py [--date 2026-12-01] [--n 14]\n      python3 daily_trend.py --date 2026-12-12 --refetch   (장면판이 빠진 편만 다시 받기)\n장르: fam(한국 가족·아기·부부, trend/watch_channels.json 재업로드 채널 인기순)·kp·dr·an·fmt + meme(유행 밈, 그날 틱톡 상위 해시태그 포함)·prank(몰카·整蛊·恶作剧)
결과: <쇼츠 레포>/trend/<날짜>/
  watch.md               지켜보는 채널마다 아직 안 본 인기 쇼츠 10개(기획 소재 찾기용)
  index.json, index.md   편마다 제목·채널·조회수·하루 조회수·길이·해시태그·설명
  <id>.mp4               480p 영상(커밋 안 함)
  <id>_sheet.jpg         0.5초 간격 장면 모음(Read로 본다)
  <id>_audio.txt         음량·무음 구간(원본 소리/음악/내레이션 구분 근거)
이미 본 영상은 trend/seen.json에 쌓아 다음 날 다시 고르지 않는다.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO = '/Users/ram/programming/vibecoding/쇼츠'
# 장르별 해시태그와 하루 몫. fmt = 장르와 상관없이 퍼지는 포맷(순위·반응·비교)을 배우는 칸
GENRES = {
    # 12/13 사용자 "이런영상우리는왜못찾지"(Vm5Jz30ibOk·xat6fsQjrls·EmrUi3q53Cs): 육아·부부 태그도 채널 보기도 없어 한 번도 안 들어왔다.
    # 몇 달 걸려 크는 영상이라 하루 조회수가 아니라 총 조회수로 줄 세우고, 지켜보는 채널은 인기순 목록에서 뽑는다
    'fam': (['육아일상', '귀여운아기', '신혼부부', '가족일상'], 3),
    # 12/16 사용자 "저런걸 왜 못찾았는지": 참고 7편 중 동물 5편이 한국 재업로드 채널(#강아지 #동물쇼츠)인데 an은 영어 태그만 봐서 한 번도 안 들어왔다.
    # 학교·군대 같은 한국 일상 예능(예고 노래 393만, 훈련병 176만)도 받을 장르가 없었다. fam처럼 총 조회수로 줄 세우고 100만 넘는 채널은 지켜보는 목록에 더한다
    'ank': (['강아지', '고양이', '동물쇼츠', '댕댕이', '냥이'], 3),
    'krl': (['학교', '예고', '군대', '훈련소'], 2),
    'kp': (['kpop', 'kpopidol', 'kpopfunny', 'idol'], 3),
    'dr': (['kdrama', 'kdramaedit', 'kdramascenes'], 2),
    'an': (['cuteanimals', 'funnyanimals', 'animals', 'animalrescue', 'wholesome'], 3),  # 웃김만 말고 감동도(사용자 12/02)
    'fmt': (['ranking', 'top5', 'tierlist', 'funny', 'emotional'], 2),
    # 12/11 사용자 "hYIJFP60Y10 이런 소재는 왜 우리는 못찾지": 여러 계정이 같은 밈을 하는 유행(월드컵 스쿼드 등).
    # 고정 태그 + 그날 틱톡 크리에이티브 센터 상위 해시태그(hot_tags, 매일 바뀜)를 뒤에 붙인다
    'meme': (['trend', 'meme', 'worldcupsquad', 'tiktoktrend'], 2),
    # 12/11 사용자 "B7Zy5fF0pOE 이런것도왜못찾지": 중국 길거리 장난(담배 자르고 상자 빼기). 중국어 제목도 받는다
    'prank': (['prank', '整蛊', '恶作剧', '몰카'], 2),
}

KO_GENRES = {'fam', 'ank', 'krl'}  # 한국 재업로드 채널 장르: 한글 제목만, 총 조회수 순, 채널 자동 추가


def hot_tags():
    """틱톡에서 오늘 뜨는 해시태그(나라마다 상위 3개). 실패해도 고정 태그로 돈다."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import tiktok_find
        return [t for t, _, _ in tiktok_find.hot(('KR', 'US', 'JP')) if t.replace('_', '').isalnum()]
    except Exception as e:
        print('hot_tags 실패:', e)
        return []


def fits(g, j):
    """해시태그 목록이 섞여 있어서 장르를 한 번 더 거른다."""
    text = f"{j.get('title') or ''} {j.get('description') or ''} {' '.join(j.get('tags') or [])}".lower()
    hangul = any('\uac00' <= ch <= '\ud7a3' for ch in text)
    if g == 'kp':
        return hangul or any(k in text for k in ('kpop', 'k-pop', 'idol', 'bts', 'blackpink', 'aespa', 'twice', 'stray kids', 'newjeans', 'ive ', 'seventeen'))
    if g == 'dr':
        return hangul or any(k in text for k in ('kdrama', 'k-drama', 'korean drama', 'netflix korea', 'tvn', 'jtbc'))
    if g in KO_GENRES:
        return hangul
    title = j.get('title') or ''
    letters = [ch for ch in title if ch.isalpha()]
    return bool(letters) and sum(ch.isascii() or '\uac00' <= ch <= '\ud7a3' for ch in letters) / len(letters) > 0.8


WATCH = f'{REPO}/trend/watch_channels.json'   # [{id, name, why}] 한국 가족·아기·부부 재업로드 채널. 태그에서 100만 넘는 새 채널을 찾으면 스스로 늘어난다
WATCH_PER_DAY, FAM_TAGS, WATCH_MAX = 5, 3, 60
UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36',
      'Accept-Language': 'en-US,en;q=0.9', 'Cookie': 'SOCS=CAI'}


def walk(o, k):
    if isinstance(o, dict):
        for a, b in o.items():
            if a == k:
                yield b
            else:
                yield from walk(b, k)
    elif isinstance(o, list):
        for b in o:
            yield from walk(b, k)


def popular(cid):
    """채널 쇼츠를 인기순으로 최대 48개 [(id, 제목)]. 채널 쇼츠 탭의 Popular 버튼이 부르는 주소를 그대로 부른다(요청 2건, 조회수 숫자는 안 온다)."""
    def get(u, data=None):
        h = {**UA, 'Content-Type': 'application/json'} if data else UA
        return urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=30).read().decode('utf-8', 'replace')
    h = get(f'https://www.youtube.com/channel/{cid}/shorts?hl=en&gl=US')
    d = json.loads(re.search(r'var ytInitialData = (\{.*?\});</script>', h, re.S).group(1))
    tok = next(next(walk(c, 'token')) for c in walk(d, 'chipViewModel') if c.get('text') == 'Popular')
    ver = re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', h).group(1)
    body = {'context': {'client': {'clientName': 'WEB', 'clientVersion': ver, 'hl': 'en', 'gl': 'US'}}, 'continuation': tok}
    j = json.loads(get('https://www.youtube.com/youtubei/v1/browse?prettyPrint=false', json.dumps(body).encode()))
    return [(next(walk(s, 'videoId'), None), s.get('overlayMetadata', {}).get('primaryText', {}).get('content') or '')
            for s in walk(j, 'shortsLockupViewModel')]


def watch_list():
    return json.load(open(WATCH)) if os.path.exists(WATCH) else []


def watch_cands(date, out, seen):
    """오늘 볼 채널(날마다 돌아가며 WATCH_PER_DAY곳)에서 아직 안 본 인기 1위씩. 나머지 인기 10개는 watch.md에 남긴다."""
    ws = watch_list()
    if not ws:
        return []
    r = dt.date.fromisoformat(date).toordinal() * WATCH_PER_DAY % len(ws)
    cands, md = [], [f'# {date} 지켜보는 채널 인기 쇼츠', '- 재업로드 채널이라 원본 제작자를 찾아 쓴다.', '']
    for w in (ws[r:] + ws[:r])[:WATCH_PER_DAY]:
        try:
            vs = [(i, t) for i, t in popular(w['id']) if i and i not in seen]
        except Exception as e:  # noqa: BLE001
            print(f"watch {w['name']} 실패: {type(e).__name__} {e}")
            continue
        print(f"watch {w['name']}: 안 본 인기 {len(vs)}편")
        cands += [{'id': i, 'title': t, 'tag': f"watch:{w['name']}"} for i, t in vs[:1]]
        md += [f"## {w['name']}"] + [f'- https://youtube.com/shorts/{i} {t}' for i, t in vs[:10]] + ['']
    open(f'{out}/watch.md', 'w').write('\n'.join(md))
    return cands


def watch_grow(full):
    """태그에서 찾은 100만 넘는 한국어 영상의 채널을 지켜보는 목록에 더한다."""
    ws = watch_list()
    have = {w['id'] for w in ws}
    for x in full:
        cid = (x.get('channel_url') or '').rsplit('/', 1)[-1]
        ko = any('\uac00' <= ch <= '\ud7a3' for ch in x.get('title') or '')
        if ko and cid.startswith('UC') and cid not in have and (x['views'] or 0) >= 1_000_000 and len(ws) < WATCH_MAX:
            ws.append({'id': cid, 'name': x['channel'], 'why': f"{x['url']} {x['views']:,}회 #{x['tag']}"})
            have.add(cid)
            print('지켜보는 채널 추가:', x['channel'])
    json.dump(ws, open(WATCH, 'w'), ensure_ascii=False, indent=1)


YT = ['yt-dlp', '--no-update', '--no-warnings']


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def listing(tag, n=40):
    r = sh(YT + ['--flat-playlist', '-J', '--playlist-end', str(n), f'https://www.youtube.com/hashtag/{tag}/shorts'],
           timeout=300)
    try:
        return json.loads(r.stdout).get('entries', [])
    except Exception:
        return []


def fetch(p, out, tries=3):
    """영상을 받아 장면판·소리 기록을 만든다. 12/12 13편이 전부 실패했는데 이유가 안 남아 빈 학습이 됐다 → 재시도·이유 기록."""
    mp4 = f"{out}/{p['id']}.mp4"
    err = ''
    for i in range(tries):
        if os.path.exists(mp4):
            break
        try:
            # 세로 영상은 height<=480이면 240p가 걸린다. 폭으로 고른다
            r = sh(YT + ['-f', 'bv*[width<=480]+ba/b[width<=480]/b', '--merge-output-format', 'mp4', '--remux-video', 'mp4',
                         '-o', mp4, p['url']], timeout=300)
            err = (r.stderr or r.stdout).strip()[-300:]
        except subprocess.TimeoutExpired:
            err = '300초 초과'
        if not os.path.exists(mp4) and i < tries - 1:
            time.sleep(20 * (i + 1))
    if not os.path.exists(mp4):
        p['error'] = f'download failed: {err}'
        print(p['id'], p['error'])
        return False
    p.pop('error', None)
    sh(['ffmpeg', '-y', '-v', 'error', '-i', mp4, '-vf', 'fps=2,scale=180:-2,tile=10x6',
        '-frames:v', '1', f"{out}/{p['id']}_sheet.jpg"])
    a = sh(['ffmpeg', '-i', mp4, '-af', 'volumedetect,silencedetect=n=-35dB:d=0.3', '-f', 'null', '-'])
    lines = [ln for ln in a.stderr.splitlines() if 'mean_volume' in ln or 'max_volume' in ln or 'silence_' in ln]
    open(f"{out}/{p['id']}_audio.txt", 'w').write('\n'.join(lines))
    return True


def refetch(out, seen_p):
    """이미 고른 편(index.json) 중 장면판이 없는 것만 다시 받는다."""
    picked = json.load(open(f'{out}/index.json'))
    seen = set(json.load(open(seen_p))) if os.path.exists(seen_p) else set()
    for p in picked:
        if not os.path.exists(f"{out}/{p['id']}_sheet.jpg") and fetch(p, out):
            seen.add(p['id'])
    json.dump(picked, open(f'{out}/index.json', 'w'), ensure_ascii=False, indent=1)
    json.dump(sorted(seen), open(seen_p, 'w'))
    bad = [p['id'] for p in picked if p.get('error')]
    print(f'{out}: 다시 받기 끝, 실패 {len(bad)}편 {bad}')
    return len(bad) < len(picked)


def main():
    args = sys.argv[1:]
    date = args[args.index('--date') + 1] if '--date' in args else dt.date.today().isoformat()
    n_total = int(args[args.index('--n') + 1]) if '--n' in args else sum(q for _, q in GENRES.values())
    out = f'{REPO}/trend/{date}'
    os.makedirs(out, exist_ok=True)
    seen_p = f'{REPO}/trend/seen.json'
    if '--refetch' in args:
        sys.exit(0 if refetch(out, seen_p) else 1)
    seen = set(json.load(open(seen_p))) if os.path.exists(seen_p) else set()

    hot = hot_tags()
    picked, taken = [], set()
    for g, (tags, quota) in GENRES.items():
        if g == 'meme':
            tags = tags + [t for t in hot if t not in tags][:6]
        pool = {}
        for t in tags:
            for e in listing(t):
                vid = e.get('id')
                if vid and vid not in seen and vid not in taken:
                    # 12/10: 해시태그 목록이 view_count를 안 준다(전부 None → 0편). 없으면 목록 순서로 받는다
                    pool.setdefault(vid, {**e, 'tag': t, '_rank': len(pool)})
        # 조회수만 보면 몇 년 묵은 영상이 뽑히므로 상세를 받아 하루 조회수로 다시 줄 세운다
        if any(e.get('view_count') for e in pool.values()):
            cands = sorted(pool.values(), key=lambda e: -(e.get('view_count') or 0))[:quota * 4]
        else:
            by_tag = {}
            for e in sorted(pool.values(), key=lambda e: e['_rank']):
                by_tag.setdefault(e['tag'], []).append(e)
            cands, i = [], 0
            # 12/13: fam 상세 8건이 늘어 몫의 4배 → 3배로 줄였다(합계 50건)
            # 12/13: quota*8이면 상세가 112건이라 90건쯤에서 유튜브가 막아 맨 뒤 meme·prank와 영상 받기가 전부 실패했다 → 절반으로
            while len(cands) < quota * 3 and any(len(v) > i for v in by_tag.values()):
                cands += [v[i] for v in by_tag.values() if len(v) > i]
                i += 1
            cands = cands[:quota * 3]
        if g == 'fam':
            cands = watch_cands(date, out, seen | taken) + cands[:FAM_TAGS]

        def detail(e):
            r = sh(YT + ['-J', f"https://www.youtube.com/shorts/{e['id']}"], timeout=120)
            try:
                return json.loads(r.stdout)
            except Exception:
                return None
        with ThreadPoolExecutor(6) as ex:
            details = list(ex.map(detail, cands))
        full = []
        for e, j in zip(cands, details):
            if not j:
                continue
            if not fits(g, j):
                continue
            ud = j.get('upload_date')
            age = max(1, (dt.date.today() - dt.datetime.strptime(ud, '%Y%m%d').date()).days) if ud else 365
            full.append({'id': j['id'], 'genre': g, 'tag': e['tag'], 'title': j.get('title'),
                         'channel': j.get('channel'), 'channel_url': j.get('channel_url'),
                         'views': j.get('view_count'), 'likes': j.get('like_count'),
                         'comments': j.get('comment_count'), 'duration': j.get('duration'),
                         'upload_date': ud, 'age_days': age,
                         'views_per_day': round((j.get('view_count') or 0) / age),
                         'description': (j.get('description') or '')[:600],
                         'url': f"https://youtube.com/shorts/{j['id']}"})
        # 12/13 meme·prank가 0편인데 이유가 안 남았다 → 장르마다 어디서 빠졌는지 남긴다
        print(f'{g}: 목록 {len(pool)}, 상세 시도 {len(cands)}, 상세 실패 {sum(1 for j in details if not j)}, 장르 맞음 {len(full)}')
        if g in KO_GENRES:
            watch_grow(full)
        full.sort(key=lambda x: -((x['views'] or 0) if g in KO_GENRES else x['views_per_day']))
        picked += full[:quota]
        taken |= {x['id'] for x in full[:quota]}
    picked = picked[:n_total]

    for p in picked:
        if fetch(p, out):
            seen.add(p['id'])

    json.dump(picked, open(f'{out}/index.json', 'w'), ensure_ascii=False, indent=1)
    md = [f'# {date} 조회수 상위 쇼츠 {len(picked)}편', '', f"- 오늘 틱톡 뜨는 해시태그: {' '.join('#' + t for t in hot) or '못 읽음'}", '']
    for p in picked:
        md += [f"## [{p['genre']}] {p['title']}",
               f"- 링크: {p['url']}",
               f"- 채널: {p['channel']}",
               f"- 조회수 {p['views']:,}, 하루 {p['views_per_day']:,}, 좋아요 {p['likes'] or 0:,}",
               f"- 길이 {p['duration']}초, 올린 날 {p['upload_date']}",
               f"- 장면 모음: {p['id']}_sheet.jpg", '']
    open(f'{out}/index.md', 'w').write('\n'.join(md))
    json.dump(sorted(seen), open(seen_p, 'w'))
    bad = [p for p in picked if p.get('error')]
    print(f'{out}: {len(picked)}편, 받기 실패 {len(bad)}편')


if __name__ == '__main__':
    main()
