"""스크롤 캡처 이어 붙이기: design-check 의 긴 화면 전체 길이 비교용.

usage: stitch-scroll.py <out.png> <width_pt> <height_pt> <scale> <shot0.png> <shot1.png> ...

각 캡처에서 왼쪽 위 Figma 프레임(width×height pt)만 잘라, 첫 두 장이 같은 줄을
고정 영역(상단 바·탭바)으로 본다. 그 사이 스크롤 영역의 겹침 위치를 원본 해상도에서 찾아
새로 드러난 부분만 잇고, 마지막에 하단 고정 영역을 붙인 뒤 1pt=1px 로 줄여 저장한다.
"""
import sys

import numpy as np
from PIL import Image

out, w, h, k = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
files = sys.argv[5:]
W, H = w * k, h * k
rgb = [np.asarray(Image.open(f).convert('RGB').crop((0, 0, W, H))) for f in files]
grey = [im.mean(axis=2) for im in rgb]

if len(rgb) < 2:
    top, bot = 0, H
else:
    rows = np.abs(grey[0] - grey[1]).mean(axis=1)
    moving = np.nonzero(rows >= 1)[0]
    # 첫 두 장이 같으면 스크롤이 없는 화면 — 한 장 그대로
    top, bot = (int(moving[0]), int(moving[-1]) + 1) if len(moving) else (0, H)

parts = [rgb[0][:bot]]
last = 0
for i in range(1, len(rgb)):
    prev, cur = grey[i - 1], grey[i]
    if np.abs(cur - prev).mean() < 0.5:
        break  # 끝까지 내려와 더 안 움직인다
    best, best_d = 0, float('inf')
    for d in range(k, bot - top - 40 * k):
        diff = np.abs(prev[top + d:bot:4] - cur[top:bot - d:4]).mean()
        if diff < best_d:
            best, best_d = d, diff
    parts.append(rgb[i][bot - best:bot])
    last = i
parts.append(rgb[last][bot:])
full = np.concatenate(parts)
Image.fromarray(full).resize((w, round(full.shape[0] / k)), Image.LANCZOS).save(out)
print(f'{out}: {len(parts) - 1}장, {round(full.shape[0] / k)}pt (고정 상단 {top // k} · 하단 {(H - bot) // k}pt)')
