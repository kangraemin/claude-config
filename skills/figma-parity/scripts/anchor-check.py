"""넓은 기기 폭 정렬 검사: design-check --width 용.

usage: anchor-check.py <figma.png> <wide.png> <wide_width_pt> <height_pt> <scale> [top_pt] [ignore 'a-b,c-d' pt]

Figma(360pt) 프레임 좌표를 그대로 절대배치하면 넓은 기기에서 가운데 요소가 왼쪽으로 쏠리고
오른쪽에 붙은 요소가 떨어진다. 행마다 배경과 다른 내용의 좌우 여백을 재서
Figma 에서 가운데(좌우 여백 같음)였던 줄은 넓은 폭에서도 가운데인지,
오른쪽 끝에 붙어 있던 줄은 여전히 붙어 있는지 본다. 어긋난 구간(pt)을 출력한다.
"""
import sys

import numpy as np
from PIL import Image

fig_path, wide_path, ww, h, k = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
top = int(sys.argv[6]) if len(sys.argv) > 6 else 0  # 시트처럼 프레임 아래에 붙는 부품
fig = np.asarray(Image.open(fig_path).convert('RGB').crop((0, 0, 360, h))).astype(int)
wide = np.asarray(Image.open(wide_path).convert('RGB').crop((0, top * k, ww * k, (top + h) * k)).resize((ww, h), Image.LANCZOS)).astype(int)


def margins(im):
    out = []
    for row in im:
        # 줄 양 끝 픽셀을 배경으로 본다 — 카드가 줄 대부분을 덮어도 바깥 여백이 기준이 된다
        hit_l = np.nonzero(np.abs(row - row[0]).max(axis=1) > 28)[0]
        hit_r = np.nonzero(np.abs(row - row[-1]).max(axis=1) > 28)[0]
        same_edges = np.abs(row[0] - row[-1]).max() <= 28
        if not same_edges or not len(hit_l) or not len(hit_r):
            out.append(None)  # 양 끝 색이 다르면(풀블리드·한쪽에 붙은 요소) 판단은 아래 오른쪽 규칙에 맡긴다
            continue
        out.append((int(hit_l[0]), int(len(row) - 1 - hit_r[-1])))
    return out


def right_edge(im):
    # 줄 오른쪽 끝 픽셀이 바깥 배경(왼쪽 끝)과 다르면 무언가 오른쪽 끝에 붙어 있다
    return [bool(np.abs(row[-1] - row[0]).max() > 28) for row in im]


ignore = [tuple(map(int, r.split('-'))) for r in (sys.argv[7].split(',') if len(sys.argv) > 7 and sys.argv[7] else [])]
bad = []
for y, (f, w, fr_edge, wr_edge) in enumerate(zip(margins(fig), margins(wide), right_edge(fig), right_edge(wide))):
    if any(a <= y <= b for a, b in ignore):
        continue
    if f and w:
        fl, fr = f
        wl, wr = w
        if fl >= 4 and fr >= 4 and abs(fl - fr) <= 2 and abs(wl - wr) > 4:
            bad.append((y, f'가운데였는데 좌 {wl} / 우 {wr}'))
            continue
    if fr_edge and not wr_edge and (f is None or f[0] >= 8):
        bad.append((y, '오른쪽에 붙어 있었는데 떨어짐'))

# 이어진 줄을 구간으로 묶는다
spans, start, prev, why = [], None, None, ''
for y, reason in bad + [(10**9, '')]:
    if start is not None and y != prev + 1:
        if prev - start >= 15:  # 16pt 미만(글줄 하나의 줄바꿈 차이·안티앨리어싱)은 버린다
            spans.append(f'{start}–{prev}pt {why}')
        start = None
    if start is None:
        start, why = y, reason
    prev = y
print('\n'.join(spans) if spans else 'OK')
