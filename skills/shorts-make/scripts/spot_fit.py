#!/usr/bin/env python3
"""스포트라이트(원형 밝은 영역, 바깥 어둡게) 값을 잰다: 스포트라이트 없이 만든 copy(COPY_NO_SPOT=1)와 참고의 같은 시각 프레임 밝기 비율.
사용: spot_fit.py ref.mp4 copy_nospot.mp4 t [--y0 538]  → cx cy r(원 반지름) dark(바깥 어둡기 0~1) feather(가장자리 px)"""
import sys, subprocess, numpy as np, cv2
def fr(p, t):
    r = subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-ss',str(t),'-i',p,'-frames:v','1','-f','rawvideo','-pix_fmt','gray','-s','1080x1920','-'], capture_output=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(1920, 1080).astype(float)
ref, cp, t = sys.argv[1], sys.argv[2], float(sys.argv[3])
y0 = int(sys.argv[sys.argv.index('--y0') + 1]) if '--y0' in sys.argv else 540
a, b = fr(ref, t), fr(cp, t)
k = 15
a, b = cv2.blur(a, (k, k)), cv2.blur(b, (k, k))
ratio = np.clip(a / np.maximum(b, 12), 0, 1.5)
ratio[:y0 + 10] = 1; ratio[:, :5] = 1
hi = np.percentile(ratio[y0 + 10:][b[y0 + 10:] > 40], 95)
lit = (ratio > 0.6 * hi)
m = lit.astype(np.uint8)
n, lab, st, cen = cv2.connectedComponentsWithStats(m)
j = 1 + int(np.argmax(st[1:, 4])); mm = lab == j
ys, xs = np.where(mm)
cx, cy = xs.mean(), ys.mean()
r = np.sqrt(mm.sum() / np.pi)
rx = (xs.max() - xs.min() + 1) / (ys.max() - ys.min() + 1)
out = ratio[(~mm) & (np.arange(1920)[:, None] > y0 + 10) & (b > 40)]
dark = 1 - np.median(out) / hi
# 가장자리 폭: 중심에서 방향별 비율이 90%→10%로 떨어지는 거리 차
d = np.sqrt((np.arange(1080)[None, :] - cx) ** 2 + (np.arange(1920)[:, None] - cy) ** 2)
prof = [(rr, np.median(ratio[(d >= rr) & (d < rr + 6) & (b > 40) & (np.arange(1920)[:, None] > y0 + 10)])) for rr in range(int(r * 0.6), int(r * 1.5), 6)]
lo, hi2 = 1 - dark, 1.0
p90 = next((rr for rr, v in prof if v < hi * (0.9 * hi2 + 0.1 * lo)), r); p10 = next((rr for rr, v in prof if v < hi * (0.1 * hi2 + 0.9 * lo)), r)
print(f"cx {cx:.0f} cy {cy:.0f} r {r:.0f} (가로/세로 {rx:.2f}) dark {dark:.2f} feather {max(10, p10 - p90):.0f}")
