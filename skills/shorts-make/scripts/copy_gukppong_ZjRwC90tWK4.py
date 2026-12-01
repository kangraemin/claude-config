"""K-전성시대 형식(흰 배경 카드) 따라 만들기. 사용: python3 copy_gukppong_ZjRwC90tWK4.py docs/ref-gukppong/sources/ZjRwC90tWK4.json [--out x.mp4]
JSON "card": 좌표는 참고 영상 픽셀(360x640) 기준, unit(3)을 곱해 1080x1920에 놓는다.
- video: {crop:[x,y,w,h]} 원본을 못 찾았을 때 참고 영상의 같은 구역을 확대해 대신 넣는다(found=false) / src_file이 있으면 src_in부터 맞춤
- avatar{path,cx,cy,d}, name{text,x,y,w,h}, handle{...}, title{...}
- subs[]: t0,t1,lines[{text,x,y,w,h}]  x,y,w,h = 글자 잉크 범위
"""
import argparse, json, os, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFont
W, H, FPS = 1080, 1920, 30
FD = os.path.expanduser('~/Library/Fonts/')


def fit(draw, text, fontfile, w, h, stroke=0):
    lo, hi = 10, 400
    best = None
    while lo <= hi:
        m = (lo + hi) // 2
        f = ImageFont.truetype(fontfile, m)
        b = draw.textbbox((0, 0), text, font=f, stroke_width=stroke)
        if b[2] - b[0] <= w:
            best = (f, b); lo = m + 1
        else:
            hi = m - 1
    return best


def put(draw, t, fontfile, u, fill='#000', stroke=0, by_h=False):
    f, b = fit(draw, t['text'], fontfile, t['w'] * u, t['h'] * u, stroke)
    draw.text((t['x'] * u - b[0], t['y'] * u - b[1]), t['text'], font=f, fill=fill, stroke_width=stroke, stroke_fill=fill)


def static_png(c, path, u):
    img = Image.new('RGBA', (W, H), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    av = c['avatar']
    a = Image.open(av['path']).convert('RGB').resize((av['d'] * u, av['d'] * u), Image.LANCZOS)
    m = Image.new('L', a.size, 0)
    ImageDraw.Draw(m).ellipse([0, 0, a.size[0] - 1, a.size[1] - 1], fill=255)
    img.paste(a, (int((av['cx'] - av['d'] / 2) * u), int((av['cy'] - av['d'] / 2) * u)), m)
    put(d, c['name'], FD + 'Pretendard-Black.otf', u, '#111')
    put(d, c['handle'], FD + 'Pretendard-ExtraBold.otf', u, '#111')
    put(d, c['title'], FD + 'Pretendard-Black.otf', u, '#000')
    img.save(path)


def sub_png(s, c, path, u):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for ln in s['lines']:
        put(d, ln, FD + 'Pretendard-ExtraBold.otf', u, '#000')
    img.save(path)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('json'); ap.add_argument('--out')
    a = ap.parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(a.json), '..', '..', '..'))
    d = json.load(open(a.json)); c = d['card']; u = c.get('unit', 3)
    ref = os.path.join(root, d['ref_dir'], d['id'] + '_hd.mp4')
    out = a.out or os.path.join(root, 'media/out', f"copy_{d['id']}.mp4")
    tmp = tempfile.mkdtemp(prefix='gk_')
    base = os.path.join(tmp, 'base.png'); static_png(c, base, u)
    total = d['dur']
    v = c['video']; cx, cy, cw, ch = v['crop']
    cl = d['clips'][0]
    inputs = ['-i', base]
    if cl.get('found') and cl.get('src_file'):
        src = os.path.join(root, cl['src_file'])
        inputs += ['-ss', str(cl['src_in']), '-t', str(total), '-i', src]
        vf = f"[1:v]scale={W}:-2,crop={W}:{ch * u}:{v.get('ox', 0)}:{v.get('oy', 0)}[vid]"
    else:
        inputs += ['-i', ref]
        vf = f'[1:v]crop={cw}:{ch}:{cx}:{cy},scale={cw * u}:{ch * u}:flags=lanczos[vid]'
    fc = [vf, f"[0:v][vid]overlay=0:{cy * u}:format=auto[b0]"]
    last = '[b0]'
    for j, s in enumerate(d['subs']):
        p = os.path.join(tmp, f's{j}.png'); sub_png(s, c, p, u); inputs += ['-i', p]
        fc.append(f"{last}[{j + 2}:v]overlay=0:0:enable='between(t,{s['t0']},{s['t1'] - 0.001})'[b{j + 1}]")
        last = f'[b{j + 1}]'
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(fc), '-map', last, '-map', '1:a?',
           '-t', str(total), '-r', str(FPS), '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-1500:])
    print(out)


if __name__ == '__main__':
    main()
