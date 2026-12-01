"""외국인3(krabroad) k_antenna 형식 따라 만들기: 틱톡 한 편을 다시 편집해 한국어 목소리 해설 + 초록 자막을 얹는 영상.
build_copy.py가 못 하는 것(컷마다 확대·이동, 목소리 해설 TTS, 구간별 원본 소리 섞기, 모자이크·스피너·반짝이)을 여기서 직접 한다.

사용: python3 docs/ref-krabroad/copy_krabroad_kantenna.py docs/ref-krabroad/sources/EvLT0uS50PY.json [--out media/out/copy_EvLT0uS50PY.mp4]
JSON의 clips[].place(1080 기준 s,x,y), header, texts, narration, sfx를 읽는다.
"""
import argparse, asyncio, json, math, os, subprocess, tempfile
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FD = os.path.expanduser('~/Library/Fonts/')
F_BLACK, F_XB, F_JUA = FD + 'Pretendard-Black.otf', FD + 'Pretendard-ExtraBold.otf', FD + 'Jua-Regular.ttf'
VOICE = 'ko-KR-SunHiNeural'


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode:
        raise SystemExit(' '.join(map(str, cmd))[:200] + '\n' + r.stderr.decode(errors='replace')[-1200:])


def hexrgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def text_layer(text, font_path, size, fill, stroke_w, stroke_fill=(0, 0, 0), shear=0.0, glow=None):
    f = ImageFont.truetype(font_path, size)
    bb = ImageDraw.Draw(Image.new('L', (4, 4))).textbbox((0, 0), text, font=f, stroke_width=stroke_w)
    pad = 40
    w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if glow:
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((pad - bb[0], pad - bb[1]), text, font=f, fill=glow + (255,), stroke_width=stroke_w + 6, stroke_fill=glow + (255,))
        from PIL import ImageFilter
        g = g.filter(ImageFilter.GaussianBlur(10))
        im = Image.alpha_composite(im, g)
        d = ImageDraw.Draw(im)
    d.text((pad - bb[0], pad - bb[1]), text, font=f, fill=fill + (255,), stroke_width=stroke_w, stroke_fill=stroke_fill + (255,))
    if shear:
        im = im.transform(im.size, Image.AFFINE, (1, shear, -shear * h / 2, 0, 1, 0), Image.BICUBIC)
    return np.array(im), pad


def fit_size(text, font_path, target_w, stroke_w):
    lo, hi = 20, 200
    while lo < hi:
        m = (lo + hi + 1) // 2
        f = ImageFont.truetype(font_path, m)
        bb = ImageDraw.Draw(Image.new('L', (4, 4))).textbbox((0, 0), text, font=f, stroke_width=stroke_w)
        if bb[2] - bb[0] <= target_w:
            lo = m
        else:
            hi = m - 1
    return lo


def blend(canvas, layer, x, y):
    """RGBA(layer, RGB 순서) → BGR canvas."""
    h, w = layer.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    sub = layer[y0 - y:y1 - y, x0 - x:x1 - x]
    a = sub[..., 3:4].astype(np.float32) / 255
    rgb = sub[..., :3][..., ::-1].astype(np.float32)
    roi = canvas[y0:y1, x0:x1].astype(np.float32)
    canvas[y0:y1, x0:x1] = (roi * (1 - a) + rgb * a).astype(np.uint8)


def sparkle(canvas, cx, cy, r, alpha):
    ov = canvas.copy()
    pts = np.array([[cx, cy - r], [cx + r * .16, cy - r * .16], [cx + r, cy], [cx + r * .16, cy + r * .16],
                    [cx, cy + r], [cx - r * .16, cy + r * .16], [cx - r, cy], [cx - r * .16, cy - r * .16]], np.int32)
    cv2.fillPoly(ov, [pts], (255, 255, 255), cv2.LINE_AA)
    cv2.addWeighted(ov, alpha, canvas, 1 - alpha, 0, canvas)


def spinner(canvas, cx, cy, r, t):
    for i in range(12):
        ang = 2 * math.pi * i / 12
        a = ((i - t * 10) % 12) / 12
        col = int(255 * (0.3 + 0.7 * (1 - a)))
        p0 = (int(cx + r * 0.55 * math.cos(ang)), int(cy + r * 0.55 * math.sin(ang)))
        p1 = (int(cx + r * math.cos(ang)), int(cy + r * math.sin(ang)))
        cv2.line(canvas, p0, p1, (col, col, col), 14, cv2.LINE_AA)


_rng = np.random.RandomState(7)
SPARK = [(int(_rng.uniform(300, 1000)), int(_rng.uniform(520, 1100)), int(_rng.uniform(14, 48)), _rng.uniform(0, 6.28), _rng.uniform(6, 14)) for _ in range(16)]


def mosaic(canvas, box, blk=26):
    x0, y0, x1, y1 = box
    r = canvas[y0:y1, x0:x1]
    sm = cv2.resize(r, (max(1, (x1 - x0) // blk), max(1, (y1 - y0) // blk)), interpolation=cv2.INTER_AREA)
    canvas[y0:y1, x0:x1] = cv2.resize(sm, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)


async def _tts(text, path, rate):
    import edge_tts
    await edge_tts.Communicate(text, VOICE, rate=rate).save(path)


def dur(p):
    import subprocess as sp
    return float(sp.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p], capture_output=True, text=True).stdout)


def build_audio(d, tmp, total):
    """목소리 해설(자막 묶음 단위 TTS를 자기 창에 맞춰 빠르기 조절) + 원본 소리 구간 + 효과음 → wav."""
    texts = [t for t in d['texts'] if t['style'] == 'green']
    inputs, filt = [], []
    for gi, (a, b) in enumerate(d['narration']['groups']):
        line = ' '.join(t['text'] for t in texts if t['t0'] >= a - 0.01 and t['t1'] <= b + 0.01)
        if not line:
            continue
        mp = os.path.join(tmp, f'n{gi}.mp3')
        asyncio.run(_tts(line, mp, '+8%'))
        L = dur(mp)
        win = b - a - 0.05
        tempo = max(1.0, L / win)
        inputs.append((mp, a, tempo))
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y']
    fc = []
    n = 0
    for mp, a, tempo in inputs:
        cmd += ['-i', mp]
        t = f'atempo={min(tempo, 2.0):.3f},' if tempo > 1.001 else ''
        fc.append(f'[{n}:a]{t}aresample=44100,aformat=channel_layouts=mono,volume=2.2,adelay={int(a * 1000)}[v{n}]')
        n += 1
    clips = {round(c['ref_in'], 2): c for c in d['clips']}
    for s in d['narration']['source_audio']:
        c = next(c for c in d['clips'] if abs(c['ref_in'] - s['t0']) < 0.05)
        cmd += ['-ss', str(c['src_in']), '-t', str(s['t1'] - s['t0']), '-i', os.path.join(os.getcwd(), c['src_file'])]
        fc.append(f'[{n}:a]aresample=44100,aformat=channel_layouts=mono,volume={s["gain_db"]}dB,adelay={int(s["t0"] * 1000)}[v{n}]')
        n += 1
    for sx in d['sfx']:
        # 광대역 팝: 짧은 노이즈 + 하강 사인
        cmd += ['-f', 'lavfi', '-t', '0.3', '-i', 'sine=f=1800:r=44100']
        fc.append(f'[{n}:a]afade=t=out:st=0:d=0.3,volume={sx.get("vol", 0.5)},adelay={int(sx["t"] * 1000)}[v{n}]')
        n += 1
    mix = ''.join(f'[v{i}]' for i in range(n))
    fc.append(f'{mix}amix=inputs={n}:duration=longest:normalize=0,alimiter=limit=0.95,apad=whole_dur={total}[a]')
    out = os.path.join(tmp, 'audio.wav')
    run(cmd + ['-filter_complex', ';'.join(fc), '-map', '[a]', '-t', str(total), '-ar', '44100', out])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('--out')
    a = ap.parse_args()
    d = json.load(open(a.json))
    vid = d['id']
    out = a.out or f'media/out/copy_{vid}.mp4'
    total = max(c['ref_out'] for c in d['clips'])
    nf = int(round(total * FPS))
    tmp = tempfile.mkdtemp(prefix='kant_')

    # 고정 그림층
    h = d['header']
    band_h = h['band'][3]
    l1, l2 = h['line1'], h['line2']
    s1 = fit_size(l1['text'], F_BLACK, l1['w'], 0)
    s2 = fit_size(l2['text'], F_BLACK, l2['w'], 0)
    L1, p1 = text_layer(l1['text'], F_BLACK, s1, (255, 255, 255), 0, shear=0.12)
    L2, p2 = text_layer(l2['text'], F_BLACK, s2, hexrgb(l2['color']), 0, shear=0.12)
    wm = d['watermark']
    sw = fit_size(wm['text'], F_XB, wm['w'], 0)
    LW, pw = text_layer(wm['text'], F_XB, sw, (255, 255, 255), 0)
    LW[..., 3] = (LW[..., 3] * wm['alpha']).astype(np.uint8)

    # 자막 층 미리 그림
    texts = []
    for t in d['texts']:
        st = t['style']
        col = hexrgb(t['color'])
        if st == 'green':
            tw = t['w'] if t['h'] <= 80 else 700
            sz = fit_size(t['text'], F_BLACK, tw - 18, 8)
            sz = min(sz, 70)
            lay, pad = text_layer(t['text'], F_BLACK, sz, col, 8)
            x = 540 - lay.shape[1] // 2
            y = t['y'] - pad - 4
        elif st == 'pink':
            sz = fit_size(t['text'], F_JUA, t['w'], 6)
            lay, pad = text_layer(t['text'], F_JUA, sz, col, 6)
            x, y = t['x'] - pad, t['y'] - pad
        elif st == 'pink_glow':
            lay, pad = text_layer(t['text'], F_BLACK, 105, (255, 255, 255), 0, glow=(235, 60, 100))
            x, y = t['x'] + t['w'] // 2 - lay.shape[1] // 2, t['y'] + t['h'] // 2 - lay.shape[0] // 2
        else:  # cyan
            sz = fit_size(t['text'], F_BLACK, t['w'], 6)
            lay, pad = text_layer(t['text'], F_BLACK, sz, col, 6)
            x, y = t['x'] - pad, t['y'] - pad
        texts.append((t['t0'], t['t1'], lay, x, y))

    # 영상 합성
    src = d['clips'][0]['src_file']
    cap = cv2.VideoCapture(src)
    clips = sorted(d['clips'], key=lambda c: c['ref_in'])
    audio = build_audio(d, tmp, total)
    vid_tmp = os.path.join(tmp, 'v.mp4')
    pr = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
                           '-i', '-', '-c:v', 'libx264', '-crf', '19', '-pix_fmt', 'yuv420p', vid_tmp], stdin=subprocess.PIPE)
    last = {}
    for fi in range(nf):
        t = fi / FPS + 1 / 60
        c = next((c for c in clips if c['ref_in'] <= t < c['ref_out']), clips[-1])
        st = c['src_in'] + (t - c['ref_in'])
        if c.get('hold'):
            st = c['src_in']
        key = round(st * FPS)
        if key not in last:
            cap.set(cv2.CAP_PROP_POS_MSEC, key / FPS * 1000)
            ok, fr = cap.read()
            last = {key: fr}
        fr = last[key]
        p = c['place']
        s, x0, y0 = p['s0'], p['x0'], p['y0']
        M = np.float32([[s, 0, x0], [0, s, y0]])
        can = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR, borderValue=(0, 0, 0))
        for g in d['graphics']:
            if g['t0'] <= t < g['t1']:
                if g['kind'] == '모자이크':
                    mosaic(can, tuple(g['box']))
                elif g['kind'].startswith('로딩'):
                    spinner(can, 240, 855, 125, t)
                elif g['kind'].startswith('흰 4각'):
                    ph = (t - g['t0']) / (g['t1'] - g['t0'])
                    env = math.sin(math.pi * ph)
                    for (cx, cy, r, f0, sp) in SPARK:
                        k = max(0.0, math.sin(f0 + t * sp))
                        sparkle(can, cx, cy, max(4, int(r * k)), min(1.0, 0.95 * env * (0.3 + k)))
        can[:band_h] = 0
        blend(can, L1, l1['x'] - p1, l1['y'] - p1)
        blend(can, L2, l2['x'] - p2, l2['y'] - p2)
        blend(can, LW, wm['x'] - pw, wm['y'] - pw)
        for t0, t1, lay, x, y in texts:
            if t0 <= t < t1:
                blend(can, lay, x, y)
        pr.stdin.write(can.tobytes())
    pr.stdin.close()
    pr.wait()
    os.makedirs(os.path.dirname(out), exist_ok=True)
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', vid_tmp, '-i', audio, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-shortest', out])
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    print(out)


if __name__ == '__main__':
    main()
