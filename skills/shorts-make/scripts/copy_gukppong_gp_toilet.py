"""국뽕(K-전성시대형: 흰 배경 카드) 새 편 만들기. 사용: python3 copy_gukppong_gp_toilet.py episodes/gp-free-toilet.json [--out x.mp4]
JSON: src(원본 mp4), src_in, dur, crop[x,y,w,h](원본에서 잘라 1080x891 띠로), avatar{text,bg}, name, handle, title,
subs[{t0,t1,lines[..]}], notes[{t0,t1,text,x,y}] (영상 위 노랑 주석)
레이아웃(1080x1920): 프사 d162 중심(129,189), 제목 y321, 영상 띠 y423~1314, 자막 y1338·1410
"""
import argparse, json, os, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFont
W, H, FPS = 1080, 1920, 30
FD = os.path.expanduser('~/Library/Fonts/')
BAND_Y, BAND_H = 423, 891


def font(name, size):
    return ImageFont.truetype(FD + name, size)


def center_text(d, text, f, cy, fill, maxw=None):
    b = d.textbbox((0, 0), text, font=f)
    x = (W - (b[2] - b[0])) / 2 - b[0]
    d.text((x, cy - b[1]), text, font=f, fill=fill)


def base_png(c, path):
    img = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(img)
    a = c['avatar']; dia = 162; cx, cy = 129, 189
    av = Image.new('RGB', (dia, dia), a['bg']); ad = ImageDraw.Draw(av)
    f = font('Pretendard-Black.otf', 92); b = ad.textbbox((0, 0), a['text'], font=f)
    ad.text(((dia - (b[2] - b[0])) / 2 - b[0], (dia - (b[3] - b[1])) / 2 - b[1]), a['text'], font=f, fill='white')
    m = Image.new('L', (dia, dia), 0); ImageDraw.Draw(m).ellipse([0, 0, dia - 1, dia - 1], fill=255)
    img.paste(av, (cx - dia // 2, cy - dia // 2), m)
    d.text((252, 150), c['name'], font=font('Pretendard-Black.otf', 40), fill='#111')
    d.text((246, 213), c['handle'], font=font('Pretendard-ExtraBold.otf', 31), fill='#555')
    size = 80
    while True:
        f = font('Pretendard-Black.otf', size)
        b = d.textbbox((0, 0), c['title'], font=f)
        if b[2] - b[0] <= 900: break
        size -= 2
    center_text(d, c['title'], f, 321 + (63 - (b[3] - b[1])) // 2 - 0, '#000')
    img.save(path)


def sub_png(lines, path):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    f = font('Pretendard-ExtraBold.otf', 62)
    for i, t in enumerate(lines):
        center_text(d, t, f, 1338 + 72 * i, '#000')
    img.save(path)


def note_png(n, path):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    f = font('Pretendard-ExtraBold.otf', 44); b = d.textbbox((0, 0), n['text'], font=f)
    w, h = b[2] - b[0], b[3] - b[1]; x, y = n['x'], n['y']
    d.rounded_rectangle([x - 18, y - 12, x + w + 18, y + h + 22], 10, fill=(0, 0, 0, 150))
    d.text((x - b[0], y - b[1]), n['text'], font=f, fill='#FFE600')
    img.save(path)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('json'); ap.add_argument('--out'); a = ap.parse_args()
    __import__('sys').path.insert(0, '/Users/ram/.claude/skills/shorts-make/scripts'); __import__('speech_snap').ensure(a.json)  # 컷은 항상 문장 끝에서(12/05)
    d = json.load(open(a.json)); c = d['card']
    out = a.out or f"media/out/{d['id']}.mp4"
    tmp = tempfile.mkdtemp(prefix='gk_')
    base = os.path.join(tmp, 'base.png'); base_png(c, base)
    cx, cy, cw, ch = d['crop']
    inputs = ['-loop', '1', '-framerate', str(FPS), '-i', base, '-ss', str(d['src_in']), '-t', str(d['dur']), '-i', d['src']]
    fc = [f"[1:v]crop={cw}:{ch}:{cx}:{cy},scale={W}:{BAND_H}:flags=lanczos,fps={FPS}[vid]",
          f"[0:v][vid]overlay=0:{BAND_Y}:shortest=1[b0]"]
    last = '[b0]'; k = 2
    items = [(s['t0'], s['t1'], sub_png, s['lines']) for s in d['subs']] + [(n['t0'], n['t1'], note_png, n) for n in d.get('notes', [])]
    for j, (t0, t1, fn, arg) in enumerate(items):
        p = os.path.join(tmp, f'o{j}.png'); fn(arg, p); inputs += ['-i', p]
        fc.append(f"{last}[{k}:v]overlay=0:0:enable='between(t,{t0},{t1 - 0.034})'[b{j + 1}]")
        last = f'[b{j + 1}]'; k += 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(fc), '-map', last, '-map', '1:a:0',
           '-t', str(d['dur']), '-r', str(FPS), '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-af', 'loudnorm=I=-12:TP=-1.5:LRA=7', '-c:a', 'aac', '-b:a', '192k', out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-1500:])
    import shutil; shutil.rmtree(tmp, ignore_errors=True)
    print(out)


if __name__ == '__main__':
    main()
