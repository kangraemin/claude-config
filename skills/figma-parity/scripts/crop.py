#!/usr/bin/env python3
"""Zoomed crop of the same region from figma.png and impl.png, stacked, for eyeballing small details.

usage: crop.py <report-dir> x0 y0 x1 y1 [zoom=4] [out.png]
"""
import sys
from PIL import Image

d = sys.argv[1].rstrip('/') + '/'
x0, y0, x1, y1 = map(int, sys.argv[2:6])
z = int(sys.argv[6]) if len(sys.argv) > 6 else 4
out = sys.argv[7] if len(sys.argv) > 7 else d + 'crop.png'
ims = [Image.open(d + n).convert('RGB').crop((x0, y0, x1, y1)) for n in ('figma.png', 'impl.png')]
w, h = (x1 - x0) * z, (y1 - y0) * z
o = Image.new('RGB', (w, h * 2 + 6), 'red')
for k, im in enumerate(ims):
    o.paste(im.resize((w, h), Image.NEAREST), (0, k * (h + 6)))
o.save(out)
print(out, '(top = figma, bottom = impl)')
