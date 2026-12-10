#!/usr/bin/env python3
"""매일 조회수 잘 나온 쇼츠 10개를 모은다(모델 호출 없음).

쓰는 법: python3 daily_trend.py [--date 2026-12-01] [--n 10]
결과: <쇼츠 레포>/trend/<날짜>/
  index.json, index.md   편마다 제목·채널·조회수·하루 조회수·길이·해시태그·설명
  <id>.mp4               480p 영상(커밋 안 함)
  <id>_sheet.jpg         0.5초 간격 장면 모음(Read로 본다)
  <id>_audio.txt         음량·무음 구간(원본 소리/음악/내레이션 구분 근거)
이미 본 영상은 trend/seen.json에 쌓아 다음 날 다시 고르지 않는다.
"""
import datetime as dt
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

REPO = '/Users/ram/programming/vibecoding/쇼츠'
# 장르별 해시태그와 하루 몫. fmt = 장르와 상관없이 퍼지는 포맷(순위·반응·비교)을 배우는 칸
GENRES = {
    'kp': (['kpop', 'kpopidol', 'kpopfunny', 'idol'], 3),
    'dr': (['kdrama', 'kdramaedit', 'kdramascenes'], 2),
    'an': (['cuteanimals', 'funnyanimals', 'animals', 'animalrescue', 'wholesome'], 3),  # 웃김만 말고 감동도(사용자 12/02)
    'fmt': (['ranking', 'top5', 'tierlist', 'funny', 'emotional'], 2),
}


def fits(g, j):
    """해시태그 목록이 섞여 있어서 장르를 한 번 더 거른다."""
    text = f"{j.get('title') or ''} {j.get('description') or ''} {' '.join(j.get('tags') or [])}".lower()
    hangul = any('\uac00' <= ch <= '\ud7a3' for ch in text)
    if g == 'kp':
        return hangul or any(k in text for k in ('kpop', 'k-pop', 'idol', 'bts', 'blackpink', 'aespa', 'twice', 'stray kids', 'newjeans', 'ive ', 'seventeen'))
    if g == 'dr':
        return hangul or any(k in text for k in ('kdrama', 'k-drama', 'korean drama', 'netflix korea', 'tvn', 'jtbc'))
    title = j.get('title') or ''
    letters = [ch for ch in title if ch.isalpha()]
    return bool(letters) and sum(ch.isascii() or '\uac00' <= ch <= '\ud7a3' for ch in letters) / len(letters) > 0.8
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


def main():
    args = sys.argv[1:]
    date = args[args.index('--date') + 1] if '--date' in args else dt.date.today().isoformat()
    n_total = int(args[args.index('--n') + 1]) if '--n' in args else 10
    out = f'{REPO}/trend/{date}'
    os.makedirs(out, exist_ok=True)
    seen_p = f'{REPO}/trend/seen.json'
    seen = set(json.load(open(seen_p))) if os.path.exists(seen_p) else set()

    picked, taken = [], set()
    for g, (tags, quota) in GENRES.items():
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
            while len(cands) < quota * 8 and any(len(v) > i for v in by_tag.values()):
                cands += [v[i] for v in by_tag.values() if len(v) > i]
                i += 1
            cands = cands[:quota * 8]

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
        full.sort(key=lambda x: -x['views_per_day'])
        picked += full[:quota]
        taken |= {x['id'] for x in full[:quota]}
    picked = picked[:n_total]

    for p in picked:
        mp4 = f"{out}/{p['id']}.mp4"
        sh(YT + ['-f', 'bv*[height<=480]+ba/b[height<=480]/b', '--merge-output-format', 'mp4', '--remux-video', 'mp4',
                 '-o', mp4, p['url']], timeout=300)
        if not os.path.exists(mp4):
            p['error'] = 'download failed'
            continue
        sh(['ffmpeg', '-y', '-v', 'error', '-i', mp4, '-vf', 'fps=2,scale=180:-2,tile=10x6',
            '-frames:v', '1', f"{out}/{p['id']}_sheet.jpg"])
        a = sh(['ffmpeg', '-i', mp4, '-af', 'volumedetect,silencedetect=n=-35dB:d=0.3', '-f', 'null', '-'])
        lines = [ln for ln in a.stderr.splitlines() if 'mean_volume' in ln or 'max_volume' in ln or 'silence_' in ln]
        open(f"{out}/{p['id']}_audio.txt", 'w').write('\n'.join(lines))
        seen.add(p['id'])

    json.dump(picked, open(f'{out}/index.json', 'w'), ensure_ascii=False, indent=1)
    md = [f'# {date} 조회수 상위 쇼츠 {len(picked)}편', '']
    for p in picked:
        md += [f"## [{p['genre']}] {p['title']}",
               f"- 링크: {p['url']}",
               f"- 채널: {p['channel']}",
               f"- 조회수 {p['views']:,}, 하루 {p['views_per_day']:,}, 좋아요 {p['likes'] or 0:,}",
               f"- 길이 {p['duration']}초, 올린 날 {p['upload_date']}",
               f"- 장면 모음: {p['id']}_sheet.jpg", '']
    open(f'{out}/index.md', 'w').write('\n'.join(md))
    json.dump(sorted(seen), open(seen_p, 'w'))
    print(f'{out}: {len(picked)}편')


if __name__ == '__main__':
    main()
