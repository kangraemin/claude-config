#!/usr/bin/env python3
"""참고 프레임의 색 글자(노랑·청록·흰)와 후보 글꼴을 맞대어 어느 글꼴인지 고른다(눈대중 금지).
사용: fit_font.py ref.mp4 t "글자" x0 y0 x1 y1 --color yellow|cyan|white|pink
 (x0..y1 = measure_subs.py가 잰 글자 색 범위). 글꼴별 겹침(IoU) 순위를 출력한다.
"""
import sys, glob, os, argparse, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
W, H = 1080, 1920
FD = [os.path.expanduser('~/Library/Fonts/*'), os.path.expanduser('~/programming/vibecoding/쇼츠/assets/fonts_cand/*')]
COL = {'yellow': lambda r, g, b: (r > 200) & (g > 235) & (b < 45), 'cyan': lambda r, g, b: (r < 70) & (g > 230) & (b > 220),
       'pink': lambda r, g, b: (r > 230) & (g < 110) & (b > 60) & (b < 150), 'white': lambda r, g, b: (r > 235) & (g > 235) & (b > 235)}


def frame(path, t):
    b = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', str(t), '-i', path, '-frames:v', '1', '-vf', f'scale={W}:{H}',
                        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(H, W, 3).astype(int)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ref'); ap.add_argument('t', type=float); ap.add_argument('text')
    ap.add_argument('x0', type=int); ap.add_argument('y0', type=int); ap.add_argument('x1', type=int); ap.add_argument('y1', type=int)
    ap.add_argument('--color', default='yellow')
    a = ap.parse_args()
    fr = frame(a.ref, a.t)
    m = COL[a.color](fr[:, :, 0], fr[:, :, 1], fr[:, :, 2])
    pad = 8
    ref = m[a.y0 - pad:a.y1 + pad + 1, a.x0 - pad:a.x1 + pad + 1].astype(np.uint8)
    bw, bh = a.x1 - a.x0 + 1, a.y1 - a.y0 + 1
    res = []
    for pth in sum([glob.glob(g) for g in FD], []):
        if not pth.lower().endswith(('.ttf', '.otf')):
            continue
        try:
            size = 100
            f = ImageFont.truetype(pth, size)
            d = ImageDraw.Draw(Image.new('L', (8, 8)))
            b = d.textbbox((0, 0), a.text, font=f)
            size = max(8, int(size * bw / max(1, b[2] - b[0])))
            f = ImageFont.truetype(pth, size)
            b = d.textbbox((0, 0), a.text, font=f)
            im = Image.new('L', (bw + 2 * pad, bh + 2 * pad), 0)
            ImageDraw.Draw(im).text((pad - b[0], pad - b[1]), a.text, font=f, fill=255)
            m2 = (np.array(im) > 127).astype(np.uint8)
            # 세로 비율이 다르면 세로를 늘려 맞춘다(폭 기준 크기가 높이와 다르면 감점)
            hr = (b[3] - b[1]) / bh
            inter = (m2 & ref).sum(); uni = (m2 | ref).sum()
            res.append((inter / max(1, uni), os.path.basename(pth), size, round(hr, 2)))
        except Exception:
            pass
    for r in sorted(res, reverse=True)[:8]:
        print(f'iou={r[0]:.3f} {r[1]} size={r[2]} 높이비={r[3]}')


if __name__ == '__main__':
    main()
