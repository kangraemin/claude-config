#!/usr/bin/env python3
"""참고 쇼츠가 긴 원본의 어느 구간을 썼는지 소리로 찾는다(12/05 사용자 "저부분 잘 찾아낼수있지").
참고 소리를 창(기본 1.5초)마다 잘라 원본 전체와 정규화 상관을 내고, 이어지는 창을 구간으로 묶는다.
참고에 배경음악이 깔린 구간은 상관이 0.2~0.4로 낮아도 원본 시각이 창 길이만큼씩 고르게 늘면 같은 구간이다.
  python3 ref_locate.py 참고.mp4 원본.mp4 [--win 1.5]
출력: 창마다 "ref t -> src t corr", 끝에 묶은 구간 "SPAN 원본a~b (참고a~b)", RESULT: OK n | FAIL
"""
import argparse, os, subprocess, sys, tempfile
import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve

SR = 8000


def wav(path, out):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-ac', '1', '-ar', str(SR), out], check=True)
    a, _ = sf.read(out)
    return a.astype(np.float64)


def locate(ref, src, win=1.0):
    """참고 창마다 (참고 t, 원본 t, 상관)을 돌려준다. 원본 파일이 바뀌지 않았으면 캐시를 쓴다."""
    import json
    key = f'{os.path.getsize(ref)}-{os.path.getsize(src)}-{win}'
    cache = f'{ref}.locate.{os.path.basename(src)}.json'
    if os.path.exists(cache):
        c = json.load(open(cache))
        if c.get('key') == key: return [tuple(h) for h in c['hits']]
    with tempfile.TemporaryDirectory() as d:
        r = wav(ref, os.path.join(d, 'r.wav'))
        s = wav(src, os.path.join(d, 's.wav'))
    n = int(win * SR)
    e = np.sqrt(np.maximum(fftconvolve(s ** 2, np.ones(n), 'valid'), 1e-9))
    hits = []
    for t in np.arange(0, len(r) / SR - win, win):
        c = r[int(t * SR):int(t * SR) + n]
        c = c - c.mean()
        if np.linalg.norm(c) < 1e-3: continue
        x = fftconvolve(s, c[::-1], 'valid') / e / np.linalg.norm(c)
        i = int(x.argmax())
        hits.append((float(t), i / SR, float(x[i])))
    json.dump({'key': key, 'hits': hits}, open(cache, 'w'))
    return hits


def trusted(hits, win=1.0, strong=.4):
    """믿을 만한 창만 남긴다: 상관이 strong 이상이거나, 앞뒤 2창 안 이웃과 원본 시각이 같이 움직인다.
    참고에 배경음악이 깔리면 상관이 0.2~0.4로 낮아도 이웃과 이어지면 같은 구간이다(12/07 ITZY 참고 36~54초)."""
    out = []
    for k, (t, st, c) in enumerate(hits):
        ok = c >= strong
        for j in range(max(0, k - 2), min(len(hits), k + 3)):
            if j == k or ok: continue
            t2, st2, _ = hits[j]
            ok = abs((st2 - st) - (t2 - t)) <= 1.5 * win
        if ok: out.append((t, st, c))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ref'); ap.add_argument('src')
    ap.add_argument('--win', type=float, default=1.5)
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as d:
        r = wav(a.ref, os.path.join(d, 'r.wav'))
        s = wav(a.src, os.path.join(d, 's.wav'))
    n = int(a.win * SR)
    e = np.sqrt(np.maximum(fftconvolve(s ** 2, np.ones(n), 'valid'), 1e-9))
    hits = []
    for t in np.arange(0, len(r) / SR - a.win, a.win):
        c = r[int(t * SR):int(t * SR) + n]
        c = c - c.mean()
        if np.linalg.norm(c) < 1e-3:
            continue
        x = fftconvolve(s, c[::-1], 'valid') / e / np.linalg.norm(c)
        i = int(x.argmax())
        hits.append((t, i / SR, float(x[i])))
        print(f'ref {t:6.1f} -> src {i / SR:7.1f}  corr {x[i]:.2f}')
    # 이어지는 창 묶기: 원본 시각 차가 창 길이 ±0.6초면 같은 구간
    spans, cur = [], None
    for t, st, c in hits:
        if cur and abs((st - cur['s1']) - (t - cur['r1'])) < 0.6:
            cur.update(r1=t, s1=st, cs=cur['cs'] + [c])
        else:
            if cur: spans.append(cur)
            cur = dict(r0=t, r1=t, s0=st, s1=st, cs=[c])
    if cur: spans.append(cur)
    good = [p for p in spans if max(p['cs']) >= 0.5 or len(p['cs']) >= 3]
    for p in good:
        print(f"SPAN 원본 {p['s0']:.1f}~{p['s1'] + a.win:.1f}  (참고 {p['r0']:.1f}~{p['r1'] + a.win:.1f}, 창 {len(p['cs'])}개, 최고 {max(p['cs']):.2f})")
    print(f'RESULT: OK {len(good)}' if good else 'RESULT: FAIL 맞는 구간 없음(원본이 아닐 수 있음)')


if __name__ == '__main__':
    main()
