"""참고 영상의 효과음을 뽑아 효과음 후보 중 가장 같은 소리를 찾는다.
효과음은 하나로 정해 두지 않는다. 참고할 영상들이 그 순간에 쓰는 소리를 찾아 쓴다(사용자 12/02).

사용:
  python3 ref_sfx_match.py --ref 참고.mp4@45.00 --ref 참고2.mp4@16.97 --cand 후보폴더 [--win 0.4]
  --ref  참고 영상@소리 시각(초). 컷 순간이면 컷 시각을 넣으면 컷 뒤 --win 초 안에서 찾는다.
  --cand 효과음 사이트(freesound·mixkit·pixabay 등)에서 받은 후보 mp3/wav 폴더
출력: 참고마다 소리 모양(때림 시각·간격·대역), 후보 상위 5개(점수 낮을수록 비슷).
"""
import argparse, glob, os, subprocess
import numpy as np

SR = 44100
EDGES = [200, 800, 1600, 3200, 6400, 12800, 20000]


def load(f, ss=None, d=None):
    cmd = ['ffmpeg', '-nostdin', '-v', 'error']
    if ss is not None:
        cmd += ['-ss', str(max(ss, 0)), '-t', str(d)]
    cmd += ['-i', f, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-']
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.int16).astype(float) / 32768


def hp(x, lo=2500):
    X = np.fft.rfft(x); X[np.fft.rfftfreq(len(x), 1 / SR) < lo] = 0
    return np.fft.irfft(X, len(x))


def hits(x, k=6):
    """2ms 단위 고음 에너지에서 튀는 때림 시각(ms)."""
    h = hp(x); n = 88
    e = np.array([np.sqrt(np.mean(h[i:i + n] ** 2)) for i in range(0, len(h) - n, n)]) + 1e-12
    med = np.median(e); out = []
    for i in range(1, len(e) - 1):
        if e[i] > k * med and e[i] >= e[i - 1] and e[i] >= e[i + 1] and e[i] > 0.3 * e.max():
            if not out or i - out[-1] > 15:
                out.append(i)
    return [i * 2 for i in out], e


def bands(x, at_ms):
    i = int(at_ms / 1000 * SR); seg = x[i:i + int(0.015 * SR)]
    if len(seg) < 64:
        return np.zeros(len(EDGES) - 1)
    F = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 2048)) ** 2
    ff = np.fft.rfftfreq(2048, 1 / SR)
    v = np.array([F[(ff >= a) & (ff < b)].sum() for a, b in zip(EDGES, EDGES[1:])])
    v[0] = 0  # 저음은 원본 동물 소리·음악이 섞여 비교에서 뺀다
    return v / (v.sum() + 1e-12)


def shape(x):
    hs, _ = hits(x)
    if not hs:
        return None
    gaps = np.diff(hs).tolist()
    return {'hits': hs, 'gaps': gaps, 'bands': np.mean([bands(x, h) for h in hs[:3]], axis=0),
            'dur': len(x) / SR}


def score(r, c):
    s = np.abs(r['bands'] - c['bands']).sum()  # 소리 빛깔 차이(0~2)
    s += 0.5 * abs(len(r['hits'][:3]) - len(c['hits'][:3]))  # 때림 수 차이
    if r['gaps'] and c['gaps']:
        s += abs(r['gaps'][0] - c['gaps'][0]) / 100  # 첫 간격 차이 100ms당 1
    elif r['gaps'] or c['gaps']:
        s += 1
    return s


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--ref', action='append', required=True)
    ap.add_argument('--cand', required=True)
    ap.add_argument('--win', type=float, default=0.4)
    a = ap.parse_args()
    cands = {}
    for f in sorted(glob.glob(os.path.join(a.cand, '*.mp3')) + glob.glob(os.path.join(a.cand, '*.wav'))):
        x = load(f)
        if len(x) < 400:
            continue
        hs, _ = hits(x)
        # 긴 후보는 때림마다 잘라 여러 조각으로 본다(모음 파일 대비)
        for h0 in (hs[:8] or [0]):
            seg = x[max(0, int((h0 - 5) / 1000 * SR)):int((h0 + a.win * 1000) / 1000 * SR)]
            sh = shape(seg)
            if sh:
                cands[f'{os.path.basename(f)}@{h0 / 1000:.3f}'] = sh
    for r in a.ref:
        f, t = r.rsplit('@', 1)
        x = load(f, float(t), a.win)
        rs = shape(x)
        if not rs:
            print(f'{r}: 컷 뒤 {a.win}초 안에 튀는 효과음 없음'); continue
        print(f"{r}: 때림 {rs['hits'][:4]}ms 간격 {rs['gaps'][:3]} 대역 {np.round(rs['bands'], 2).tolist()}")
        for k, v in sorted(cands.items(), key=lambda kv: score(rs, kv[1]))[:5]:
            print(f"  {score(rs, v):.2f} {k} 때림 {v['hits'][:3]} 간격 {v['gaps'][:2]}")
