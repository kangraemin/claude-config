"""이미지 에셋 검사: design-check 가 시작 전에 돌린다.

usage: asset-check.py <assets_dir> <screens.json>

스크린샷 대조로는 안 보이는 에셋 결함을 잡는다.
- 매트 테두리: 밝은 배경(#F5F5F7 등)에서 오려낸 PNG 는 가장자리에 그 색이 섞여 있다.
  픽스처 배경이 같은 색이면 일치율에 안 잡히고, 진한 배경·실기기에서만 흰 선으로 보인다.
- 불투명 PNG: 배경을 품은 그림은 다른 색 위에서 네모 상자로 보인다.
  screens.json opaqueAssets 에 놓이는 곳의 색(또는 컨테이너를 꽉 채우면 fill)을 적고, 테두리 색과 대조한다.
"""
import glob
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

root = sys.argv[1]
import json

opaque = json.load(open(sys.argv[2])).get('opaqueAssets', {})
bad = 0
for f in sorted(glob.glob(os.path.join(root, '**/*.png'), recursive=True)):
    name = os.path.relpath(f, root)
    a = np.asarray(Image.open(f).convert('RGBA')).astype(float)
    al = a[..., 3]
    if (al < 255).sum() == 0:
        where = opaque.get(name)
        # 네 모서리 2×2 — 둥근 타일을 품은 그림은 변 가운데가 타일 색이라 모서리가 실제 바깥 배경이다
        border = np.concatenate([a[:2, :2], a[:2, -2:], a[-2:, :2], a[-2:, -2:]]).reshape(-1, 4)[:, :3].mean(0)
        if where is None:
            print(f'✗ {name}: 불투명(테두리 {border.round().astype(int).tolist()}) — 투명 PNG 로 바꾸거나 screens.json opaqueAssets 에 놓이는 색/fill 을 적는다')
            bad += 1
        elif where != 'fill':
            want = np.array([int(where[i:i + 2], 16) for i in (1, 3, 5)])
            if np.abs(border - want).max() > 4:
                print(f'✗ {name}: 테두리 {border.round().astype(int).tolist()} ≠ 놓이는 곳 {where} — 네모 상자로 보인다')
                bad += 1
        continue
    solid = al >= 128
    d = ndimage.distance_transform_edt(solid)
    edge, inner = (d > 0) & (d <= 1.5), d > 3
    if inner.sum() == 0 or edge.sum() == 0:
        continue
    _, (iy, ix) = ndimage.distance_transform_edt(~inner, return_indices=True)
    lum = a[..., :3].mean(-1)
    lighter = ((lum - lum[iy, ix])[edge] > 30).mean()
    # 투명 픽셀 RGB 가 밝으면 밝은 배경 위에서 오려낸 것 (깨끗한 내보내기는 투명부가 0,0,0)
    clear = a[al == 0][:, :3]
    matte = clear.size and clear.mean() > 150
    if lighter > 0.10 and matte:
        print(f'✗ {name}: 가장자리 {lighter * 100:.0f}% 가 안쪽보다 밝음 + 투명부 매트색 {clear.mean(0).round().astype(int).tolist()} — 흰 테두리(디프린지 필요)')
        bad += 1
print('에셋 OK' if not bad else f'에셋 문제 {bad}건')
sys.exit(1 if bad else 0)
