"""밝은 배경 위에서 오려 낸 PNG 의 흰 테두리 제거 (asset-check 가 '흰 테두리'로 잡은 파일용).

usage: defringe.py <in.png> <out.png> [matte '#F5F5F7']

가장자리 3px 의 픽셀을 '안쪽 깨끗한 색'과 매트색 사이의 혼합으로 보고 알파를 역산한다.
투명 픽셀의 RGB 도 가까운 색으로 채워 확대 보간 때 밝은 선이 번지지 않게 한다.
가능하면 이 스크립트보다 Figma 에서 SVG(벡터) / 투명 PNG 로 다시 받는 게 낫다.
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

src, out = sys.argv[1], sys.argv[2]
hexc = sys.argv[3] if len(sys.argv) > 3 else '#F5F5F7'
B = np.array([int(hexc[i:i + 2], 16) for i in (1, 3, 5)], float)
a = np.asarray(Image.open(src).convert('RGBA')).astype(float)
rgb, al = a[..., :3], a[..., 3]
dist = ndimage.distance_transform_edt(al >= 255)
clean = dist > 3
_, (iy, ix) = ndimage.distance_transform_edt(~clean, return_indices=True)
C = rgb[iy, ix]
den = C - B
est = np.clip(((rgb - B) * den).sum(-1) / np.maximum((den * den).sum(-1), 1), 0, 1)
fix = (al > 0) & ~clean & ((den * den).sum(-1) > 900)
newal, newrgb = al.copy(), rgb.copy()
newal[fix] = est[fix] * al[fix]
newrgb[fix] = C[fix]
z = newal <= 0
_, (jy, jx) = ndimage.distance_transform_edt(z, return_indices=True)
newrgb[z] = newrgb[jy, jx][z]
Image.fromarray(np.dstack([newrgb, newal]).clip(0, 255).astype(np.uint8), 'RGBA').save(out, optimize=True)
print(f'{out}: 가장자리 {int(fix.sum())}px 복원')
