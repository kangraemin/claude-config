#!/usr/bin/env python3
"""Find how far a region of the implementation is offset from Figma.

usage: shift.py <report-dir> x0 y0 x1 y1 [range_x] [range_y]
  Coordinates are Figma pt (report images are 1pt = 1px).
  Prints the 3 best (score, dx, dy) and the score at (0,0).
  dy > 0  → impl is LOWER than Figma by dy pt → reduce top margin/padding above it by dy.
  dx > 0  → impl is further RIGHT.
Narrow the box to one element (a title, a chip) — a big box mixes offsets and lies.
"""
import sys
from PIL import Image, ImageChops, ImageStat

d = sys.argv[1].rstrip('/') + '/'
x0, y0, x1, y1 = map(int, sys.argv[2:6])
rx = int(sys.argv[6]) if len(sys.argv) > 6 else 4
ry = int(sys.argv[7]) if len(sys.argv) > 7 else 8
f = Image.open(d + 'figma.png').convert('L')
i = Image.open(d + 'impl.png').convert('L')
a = f.crop((x0, y0, x1, y1))
res = []
for dx in range(-rx, rx + 1):
    for dy in range(-ry, ry + 1):
        b = i.crop((x0 + dx, y0 + dy, x1 + dx, y1 + dy))
        res.append((int(ImageStat.Stat(ImageChops.difference(a, b)).sum[0]), dx, dy))
res.sort()
print('best:', res[:3], ' at(0,0):', [r for r in res if r[1] == 0 and r[2] == 0])
