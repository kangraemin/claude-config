"""행별 어긋남: 같은 크기(1pt=1px)로 맞춘 figma.png / impl.png 에서 글자·요소 행마다 (dx, dy) 를 찾는다.

usage: offset-check.py <figma.png> <impl.png> [min_px=1] [ignore 'a-b,c-d']

일치율은 1~2pt 어긋남을 0.1% 도 안 깎는다. 그런데 공용 컴포넌트(섹션 제목 등)가 늘 2pt 떠 있으면
화면마다 같은 어긋남이 반복된다. Figma 쪽에서 내용이 있는 가로 띠(행)를 찾아 띠마다 ±4px 안에서
가장 잘 맞는 이동량을 구하고, (0,0) 보다 확실히 나은(오차 20% 이상 감소) 이동이 min_px 이상이면 출력한다.
출력이 없으면 OK. 회색 마스크(128,128,128) 경계는 띠로 치지 않는다.
"""
import sys

import numpy as np
from PIL import Image

a = np.asarray(Image.open(sys.argv[1]).convert('L'), dtype=np.float32)
b = np.asarray(Image.open(sys.argv[2]).convert('L'), dtype=np.float32)
min_px = int(sys.argv[3]) if len(sys.argv) > 3 else 1
ignore = []
if len(sys.argv) > 4 and sys.argv[4]:
    ignore = [tuple(map(int, r.split('-'))) for r in sys.argv[4].split(',')]
H, W = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
a, b = a[:H, :W], b[:H, :W]
R = 4

# 행의 '내용' = 행 안 밝기 변화량. 배경만 있는 행은 거의 0. 마스크(128 회색) 경계는 내용이 아니다
grad = np.abs(np.diff(a, axis=1))
masked = (a == 128) & (b == 128)
grad[masked[:, 1:] | masked[:, :-1]] = 0
ink = grad.max(axis=1) > 40
bands, y = [], 0
while y < H:
    if ink[y]:
        y0 = y
        while y < H and ink[y]:
            y += 1
        if 4 <= y - y0 <= 80:
            bands.append((y0, y))
    y += 1

out = []
for y0, y1 in bands:
    if y0 < R or y1 > H - R or any(lo <= y0 and y1 <= hi for lo, hi in ignore):
        continue
    cols = np.nonzero(grad[y0:y1].max(axis=0) > 40)[0]
    if len(cols) < 4:
        continue
    x0, x1 = max(R, int(cols[0]) - 2), min(W - R, int(cols[-1]) + 3)
    ref = a[y0:y1, x0:x1]

    def err(dx, dy):
        return float(np.abs(b[y0 + dy:y1 + dy, x0 + dx:x1 + dx] - ref).mean())

    e0 = err(0, 0)
    best = min(((err(dx, dy), dx, dy) for dy in range(-R, R + 1) for dx in range(-R, R + 1)), key=lambda t: t[0])
    e, dx, dy = best
    if max(abs(dx), abs(dy)) >= min_px and e < e0 * 0.8 and e0 > 2:
        out.append(f'y {y0}-{y1} x {x0}-{x1}: dx {dx:+d} dy {dy:+d} (앱이 {"아래" if dy > 0 else "위" if dy < 0 else "제자리"}{", 오른쪽" if dx > 0 else ", 왼쪽" if dx < 0 else ""})')
print('\n'.join(out) if out else 'OK')
