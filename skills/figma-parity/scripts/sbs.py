#!/usr/bin/env python3
"""Side-by-side: figma | impl | 50% blend | diff mask, for one design-check report dir.

usage: sbs.py <report-dir> [out.png]
  report-dir = design/report/<screen>  (needs figma.png, impl.png — written by design-check)
The blend column shows ghosting where things are offset; the diff column (|Δ|>30 → white) shows where.
Open the output with the Read tool to look at it.
"""
import sys
from PIL import Image, ImageChops

d = sys.argv[1].rstrip('/') + '/'
out = sys.argv[2] if len(sys.argv) > 2 else d + 'sbs.png'
f = Image.open(d + 'figma.png').convert('RGB')
i = Image.open(d + 'impl.png').convert('RGB')
if i.size != f.size:
    i = i.resize(f.size)
blend = Image.blend(f, i, 0.5)
diff = ImageChops.difference(f, i).convert('L').point(lambda v: 255 if v > 30 else 0).convert('RGB')
W = f.width
o = Image.new('RGB', (W * 4 + 30, f.height), 'white')
for k, im in enumerate([f, i, blend, diff]):
    o.paste(im, (k * (W + 10), 0))
o.save(out)
print(out)
