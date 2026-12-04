#!/usr/bin/env python3
"""1단계: 조회수 날 만한 원본 영상을 근거와 함께 찾는다(모델 호출 없음).

근거 = 그 채널 평소(최근 영상 조회수 중간값) 대비 몇 배 잘 나왔나(아웃라이어 배수).
조회수만 보면 큰 채널 영상만 뽑힌다. 평소보다 튄 영상이 내용 때문에 뜬 영상이다(웃김만이 아니라 감동·슬픔·놀라움도, 사용자 12/02).
(ScrapeCreators outlier-post-finder 방법을 yt-dlp로 대체)

쓰는 법:
  python3 find_sources.py --search "aespa variety funny" [--n 20]
  python3 find_sources.py --channel https://www.youtube.com/@aespa --tab videos|shorts [--n 60]
결과: 아웃라이어 배수 순 표(마크다운). 배수 3배 이상 + 공식 채널이 후보.
"""
import json
import statistics
import subprocess
import sys

YT = ['yt-dlp', '--no-update', '--no-warnings', '--flat-playlist', '-J']
_median_cache = {}


def flat(url, n):
    r = subprocess.run(YT + ['--playlist-end', str(n), url], capture_output=True, text=True, timeout=300)
    try:
        return json.loads(r.stdout).get('entries', []) or []
    except Exception:
        return []


def channel_median(ch_url, tab):
    key = (ch_url, tab)
    if key not in _median_cache:
        vs = [e.get('view_count') for e in flat(f'{ch_url}/{tab}', 40) if e.get('view_count')]
        _median_cache[key] = (statistics.median(vs) if vs else None, len(vs))
    return _median_cache[key]


def main():
    if '-h' in sys.argv or '--help' in sys.argv or not {'--channel', '--search'} & set(sys.argv):
        print(__doc__ or '--channel <주소> | --search <말>')
        return
    a = sys.argv[1:]
    n = int(a[a.index('--n') + 1]) if '--n' in a else 20
    rows = []
    if '--channel' in a:
        ch = a[a.index('--channel') + 1].rstrip('/')
        tab = a[a.index('--tab') + 1] if '--tab' in a else 'videos'
        es = flat(f'{ch}/{tab}', n)
        vs = [e['view_count'] for e in es if e.get('view_count')]
        med = statistics.median(vs) if vs else None
        for e in es:
            rows.append((e, ch, med, len(vs)))
    else:
        q = a[a.index('--search') + 1]
        for e in flat(f'ytsearch{n}:{q}', n):
            ch = e.get('channel_url') or (f"https://www.youtube.com/channel/{e['channel_id']}" if e.get('channel_id') else None)
            if not ch:
                continue
            tab = 'shorts' if (e.get('duration') or 99) <= 60 else 'videos'
            med, k = channel_median(ch, tab)
            rows.append((e, ch, med, k))
    out = []
    for e, ch, med, k in rows:
        v = e.get('view_count')
        if not v or not med:
            continue
        out.append((v / med, v, med, k, e))
    out.sort(key=lambda x: -x[0])
    print('| 배수 | 조회수 | 채널 중간값(편수) | 길이 | 채널 | 제목 | 링크 |')
    print('|---|---|---|---|---|---|---|')
    for x, v, med, k, e in out:
        print(f"| {x:.1f} | {v:,} | {int(med):,} ({k}) | {e.get('duration') or '?'} | {e.get('channel') or ''} | "
              f"{(e.get('title') or '')[:50]} | {e.get('url')} |")


if __name__ == '__main__':
    main()
