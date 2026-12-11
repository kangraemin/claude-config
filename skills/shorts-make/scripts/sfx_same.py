#!/usr/bin/env python3
"""참고 효과음과 '같은 파일'인지 가린다(사용자 12/11: 효과음은 비슷한 것 말고 정확히 같은 파일).
쓰는 법: python3 sfx_same.py <참고 효과음 조각.wav> <후보 폴더|파일...> [--top 8]
  1) 25~600Hz 로그 스펙트로그램 코사인(0.34초, 첫 큰 소리부터)으로 후보 순위(짭쌀떡 쿵 = bassdrop_0 찾을 때 쓴 방식).
  2) 상위 후보마다 빼기 시험: 후보를 참고 조각에 시차(±50ms)·크기를 맞춰 놓고 빼서 남는 크기(dB)를 잰다.
     같은 파일이면 -15dB 넘게 줄어든다(재인코딩 손실만 남음). 비슷한 소리는 -3~-8dB에서 멈춘다.
  판정: 깨끗한 조각이면 -12dB 이하 SAME. 배경음이 깔린 조각은 배경이 남으니, 1등이 -3dB 넘게 빠지고 2등보다 3dB 넘게 더 빠지면 SAME
  (실측 12/11: 같은 파일 재인코딩 -27dB, 배경음악 깔린 같은 파일 -4.9dB, 다른 파일 전부 0.0dB).
  SAME이 아니면 '비슷한 소리'로 쓰지 말고 다른 후보·효과음 팩을 더 찾는다.
"""
import glob, os, sys
import numpy as np, librosa
SR = 22050; W = 0.34; SAME_DB = -12.0


def onset(x):
    e = np.abs(x); return int(np.argmax(e > e.max() * 0.2))


def feat(x):
    o = onset(x); x = x[o:o + int(W * SR)]
    if len(x) < int(0.25 * SR): return None
    S = np.abs(librosa.stft(x, n_fft=2048, hop_length=256)); fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    S = S[(fr >= 25) & (fr <= 600)]
    return np.log1p(S / (S.max() + 1e-9) * 100)


def cos(a, b):
    n = min(a.shape[1], b.shape[1]); a = a[:, :n].ravel(); b = b[:, :n].ravel()
    return float(a @ b / np.sqrt((a @ a) * (b @ b) + 1e-12))


def subtract(ref, cand):
    """후보를 참고에 맞춰 빼고 남은 크기(dB, 음수일수록 같은 파일)."""
    r = ref[onset(ref):]; c = cand[onset(cand):]
    from scipy.signal import correlate
    n = min(len(r), len(c), int(1.5 * SR)); r = r[:n]; c = np.pad(c, (0, max(0, n - len(c))))[:n]
    xc = correlate(r, c, mode='full', method='fft'); mid = n - 1; L = int(.05 * SR)
    lag = int(np.argmax(np.abs(xc[mid - L:mid + L + 1]))) - L   # 표본 단위 시차(mp3 앞 지연 포함)
    cc = np.roll(c, lag)
    g = (r @ cc) / (cc @ cc + 1e-12); res = r - g * cc
    return float(10 * np.log10((res @ res + 1e-12) / (r @ r + 1e-12)))


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    top = int(sys.argv[sys.argv.index('--top') + 1]) if '--top' in sys.argv else 8
    ref, _ = librosa.load(a[0], sr=SR); F0 = feat(ref)
    files = []
    for p in a[1:]:
        files += glob.glob(os.path.join(p, '*.*')) if os.path.isdir(p) else [p]
    rows = []
    for f in files:
        try: x, _ = librosa.load(f, sr=SR, duration=3)
        except Exception: continue
        if len(x) < SR * 0.25 or np.abs(x).max() < 1e-4: continue
        F = feat(x)
        if F is not None: rows.append((cos(F0, F), f, x))
    rows.sort(key=lambda r: -r[0])
    res = sorted([(subtract(ref, x), s, f) for s, f, x in rows[:top]])
    for i, (d, s, f) in enumerate(res):
        nxt = res[i + 1][0] if i + 1 < len(res) else 0.0
        same = d <= SAME_DB or (i == 0 and d <= -3 and nxt - d >= 3)
        print(f'{s:.3f} 빼기 {d:+.1f}dB {"SAME" if same else "다름"} {os.path.basename(f)}')


if __name__ == '__main__':
    main()
