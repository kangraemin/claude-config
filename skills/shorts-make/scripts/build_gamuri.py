"""해외 바이럴 1편 → 가무리 형식 한국어 쇼츠(2026-12-02, 가무리 상위 10편 측정값).
화면(1080x1920): 위 검정 띠에 제목 2줄(1줄 청록 #3ee6d0, 2줄 흰색, 굵은 고딕),
영상은 그 아래 꽉 채움(가로 영상은 잘라서), 대사 자막은 노란 글자+검정 테두리, 위에 검정 박스 이름표(청록 글자),
해설은 "**…**" 검정 박스 + 분홍/노랑 글자, 살짝 기울임. 원본 소리 + 배경음악.

사용: python3 build_gamuri.py plan.json --out out.mp4
plan.json 시각은 모두 원본 기준 초. keep 구간 밖은 잘려 나가고 자막 시각도 같이 옮겨진다.
{"src":..., "keep":[[0,20],[28.8,38.27]], "crop_cx":0.58, "video_y":520,
 "title":["1줄","2줄"], "bgm":"...mp3", "bgm_db":-24,
 "subs":[{"t0","t1","label","text"}], "narr":[{"t0","t1","text","color":"pink|yellow"}]}
"""
import argparse, json, os, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
CAND = os.path.expanduser('~/programming/vibecoding/쇼츠/assets/fonts_cand/')
FONT = CAND + 'GmarketSansTTFBold.ttf'
CYAN, YEL, PINK = (62, 230, 208), (246, 250, 40), (236, 78, 110)


def text_png(draw_fn):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    draw_fn(im)
    return im


def ctext(d, cy, s, size, fill, sw=0, swc=(0, 0, 0)):
    f = ImageFont.truetype(FONT, size)
    while d.textlength(s, font=f) > W - 60 and size > 30:
        size -= 2
        f = ImageFont.truetype(FONT, size)
    b = d.textbbox((0, 0), s, font=f, stroke_width=sw)
    x = (W - (b[2] - b[0])) // 2 - b[0]
    y = cy - (b[3] - b[1]) // 2 - b[1]
    d.text((x, y), s, font=f, fill=fill, stroke_width=sw, stroke_fill=swc)
    return (x + b[0], y + b[1], x + b[2], y + b[3])


def header(im, lines, vy):
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, vy), fill=(0, 0, 0, 255))
    cy0 = vy - 235
    ctext(d, cy0, lines[0], 92, CYAN + (255,), sw=1, swc=CYAN)
    ctext(d, cy0 + 118, lines[1], 92, (255, 255, 255, 255), sw=1, swc=(255, 255, 255))


def sub(im, label, text, cy):
    d = ImageDraw.Draw(im)
    b = ctext(d, cy, text, 66, YEL + (255,), sw=6)
    if label:
        f = ImageFont.truetype(FONT, 34)
        lb = d.textbbox((0, 0), label, font=f)
        lw, lh = lb[2] - lb[0], lb[3] - lb[1]
        x0 = (W - lw) // 2 - 12
        y1 = b[1] - 16
        d.rectangle((x0, y1 - lh - 20, x0 + lw + 24, y1), fill=(0, 0, 0, 235))
        d.text((x0 + 12 - lb[0], y1 - lh - 10 - lb[1]), label, font=f, fill=CYAN + (255,))


def narr(im, text, cy, color):
    f = ImageFont.truetype(FONT, 62)
    s = f'**{text}**'
    tmp = ImageDraw.Draw(Image.new('L', (8, 8)))
    b = tmp.textbbox((0, 0), s, font=f)
    tw, th = b[2] - b[0], b[3] - b[1]
    bw, bh = tw + 48, th + 44
    box = Image.new('RGBA', (bw, bh), (0, 0, 0, 255))
    ImageDraw.Draw(box).text((24 - b[0], 22 - b[1]), s, font=f, fill=(PINK if color == 'pink' else YEL) + (255,))
    box = box.rotate(4, expand=True, resample=Image.BICUBIC)
    im.alpha_composite(box, ((W - box.width) // 2, cy - box.height // 2))


def remap(t, keep):
    acc = 0
    for a, b in keep:
        if t < a:
            return acc
        if t <= b:
            return acc + t - a
        acc += b - a
    return acc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('plan')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    __import__('sys').path.insert(0, '/Users/ram/.claude/skills/shorts-make/scripts'); __import__('speech_snap').ensure(a.plan)  # 컷은 항상 문장 끝에서(12/05)
    p = json.load(open(a.plan))
    tmp = tempfile.mkdtemp(prefix='gamuri_')
    vy = p.get('video_y', 520)
    sub_y = p.get('sub_y', 1300)
    narr_y = p.get('narr_y', 880)
    pngs = []
    hp = os.path.join(tmp, 'head.png')
    text_png(lambda im: header(im, p['title'], vy)).save(hp)
    for i, s in enumerate(p['subs']):
        f = os.path.join(tmp, f's{i}.png')
        text_png(lambda im: sub(im, s.get('label'), s['text'], sub_y)).save(f)
        pngs.append((f, s['t0'], s['t1']))
    for i, s in enumerate(p.get('narr', [])):
        f = os.path.join(tmp, f'n{i}.png')
        text_png(lambda im: narr(im, s['text'], narr_y, s.get('color', 'pink'))).save(f)
        pngs.append((f, s['t0'], s['t1']))
    keep = p['keep']
    total = sum(b - a for a, b in keep)
    vh = H - vy
    sw, sh = p.get('src_w', 1280), p.get('src_h', 720)
    scale_w = round(sw * vh / sh)
    cx = int(scale_w * p.get('crop_cx', 0.5) - W / 2)
    cx = max(0, min(scale_w - W, cx))
    fc = []
    for i, (s0, s1) in enumerate(keep):
        fc.append(f'[0:v]trim={s0}:{s1},setpts=PTS-STARTPTS[v{i}];[0:a]atrim={s0}:{s1},asetpts=PTS-STARTPTS[a{i}]')
    fc.append(''.join(f'[v{i}][a{i}]' for i in range(len(keep))) + f'concat=n={len(keep)}:v=1:a=1[cv][ca]')
    fc.append(f'[cv]scale={scale_w}:{vh},crop={W}:{vh}:{cx}:0,fps=30[vv];'
              f'color=black:s={W}x{H}:r=30:d={total}[bg];[bg][vv]overlay=0:{vy}[b0];[b0][2:v]overlay=0:0[l0]')
    last = 'l0'
    for k, (f, t0, t1) in enumerate(pngs):
        o0, o1 = remap(t0, keep), remap(t1, keep)
        fc.append(f"[{last}][{k + 3}:v]overlay=0:0:enable='between(t,{o0:.2f},{o1:.2f})'[l{k + 1}]")
        last = f'l{k + 1}'
    db = p.get('bgm_db', -24)
    fc.append(f'[ca]aresample=44100,aformat=channel_layouts=stereo,volume={p.get("src_gain", 1.0)}[sa];'
              f'[1:a]aresample=44100,aformat=channel_layouts=stereo,volume={db}dB,'
              f'afade=t=out:st={total - 1.2}:d=1.2[ba];[sa][ba]amix=inputs=2:duration=first:normalize=0,'
              f'loudnorm=I=-14:TP=-1.5:LRA=11[aout]')
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', p['src'], '-stream_loop', '-1', '-i', p['bgm'], '-i', hp]
    for f, _, _ in pngs:
        cmd += ['-i', f]
    cmd += ['-filter_complex', ';'.join(fc), '-map', f'[{last}]', '-map', '[aout]', '-t', f'{total:.3f}',
            '-c:v', 'libx264', '-crf', '19', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '44100',
            a.out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-2000:])
    print(a.out, f'{total:.2f}s')


if __name__ == '__main__':
    main()
