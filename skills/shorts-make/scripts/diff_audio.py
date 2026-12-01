#!/usr/bin/env python3
"""참고와 따라 만든 영상의 소리 크기(0.2초 창 RMS dB)를 비교해 차이 큰 구간을 뽑는다.
사용: diff_audio.py ref.mp4 copy.mp4 [--thr 6]  → 평균 차(조용한 구간=배경음악 부족 판단), 차이 큰 구간(효과음 후보)"""
import sys, subprocess, numpy as np
def aud(p):
    r = subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-i',p,'-vn','-ac','1','-ar','16000','-f','s16le','-'], capture_output=True)
    return np.frombuffer(r.stdout, np.int16).astype(float) / 32768
a, b = aud(sys.argv[1]), aud(sys.argv[2])
thr = float(sys.argv[sys.argv.index('--thr') + 1]) if '--thr' in sys.argv else 6
n = min(len(a), len(b)); w = 3200
rows = []
for i in range(0, n - w, w):
    ra, rb = np.sqrt((a[i:i+w]**2).mean()) + 1e-6, np.sqrt((b[i:i+w]**2).mean()) + 1e-6
    rows.append((i / 16000, 20*np.log10(ra), 20*np.log10(rb)))
d = np.array([r[1] - r[2] for r in rows])
quiet = [r[1] - r[2] for r in rows if r[2] < -24]
print(f'평균 차 {d.mean():+.1f} dB, 조용한 구간(우리 -24dB 미만) 평균 차 {np.mean(quiet) if quiet else 0:+.1f} dB, 절대차 평균 {np.abs(d).mean():.1f}')
cur = None
for (t, x, y), dd in zip(rows, d):
    if abs(dd) > thr * 1.5:
        if cur and t - cur[1] < 0.25: cur[1] = t + 0.2; cur[2].append(dd)
        else:
            if cur: print(f'  {cur[0]:5.1f}-{cur[1]:5.1f}s 참고가 {np.mean(cur[2]):+.1f} dB 더 큼')
            cur = [t, t + 0.2, [dd]]
if cur: print(f'  {cur[0]:5.1f}-{cur[1]:5.1f}s 참고가 {np.mean(cur[2]):+.1f} dB 더 큼')
