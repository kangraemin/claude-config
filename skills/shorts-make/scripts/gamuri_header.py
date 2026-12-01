#!/usr/bin/env python3
"""가무리형 위 제목 띠를 잰다: python3 gamuri_header.py ref.mp4 texts.json "1줄" "2줄"  → texts.json에 header 키(띠 y1, 두 줄 글자 범위·색)를 쓴다."""
import sys, os, json
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(__file__))
from fit_font import frame, COL


def bb(m):
    ys, xs = np.where(m)
    return [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)]


ref, jp, l1, l2 = sys.argv[1:5]
fr = frame(ref, 1.0)
r, g, b = (fr[:, :, c] for c in range(3))
top = np.zeros(r.shape, bool); top[:700] = True
cy = COL['cyan'](r, g, b) & top
wh = COL['white'](r, g, b) & top
# 띠 아래 끝 = 위에서부터 검정이 이어지는 마지막 행(글자 아래 첫 비검정 행)
dark = fr.max(axis=2) < 30
band_y1 = 0
for y in range(520, 800):
    if dark[y, :].mean() < 0.9:
        band_y1 = y
        break
x, y, w, h = bb(cy)
x2, y2, w2, h2 = bb(wh & (np.arange(r.shape[0])[:, None] < band_y1))
d = json.load(open(jp)) if os.path.exists(jp) else {}
d['header'] = {'band': {'y0': 0, 'y1': band_y1, 'fill': '#000000'},
               'title': [{'text': l1, 'x': x, 'y': y, 'w': w, 'h': h, 'color': '#18f8f0'},
                         {'text': l2, 'x': x2, 'y': y2, 'w': w2, 'h': h2, 'color': '#ffffff'}]}
json.dump(d, open(jp, 'w'), ensure_ascii=False, indent=1)
print(d['header'])
