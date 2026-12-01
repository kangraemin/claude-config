"""외국인3(krabroad) k_antenna 형식 따라 만들기: 원본만(raw)에 제목 띠·번역/해설 자막·워터마크·효과음·해설 음성을 얹는다.
사용: python3 docs/ref-krabroad/copy_krabroad_ZtslxNLxS1Y.py docs/ref-krabroad/sources/ZtslxNLxS1Y.json [--out media/out/copy_ZtslxNLxS1Y.mp4]
JSON: header.band/title[], texts[](t0,t1,text,color,cx,cy,ink_h), watermark, sfx[], voice_over.ranges, cover_patch(x,y,w,h,t0,t1)
build_copy.py가 못 하는 것: 해설 음성(TTS), 가운데 정렬 구절 자막(BlackHanSans), 워터마크, 번인 자막 지우기.
"""
import argparse, json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.expanduser('~/.claude/skills/shorts-make/scripts'))
from text_styles import FONTS
W, H, FPS = 1080, 1920, 30


def ink_line(img, text, fpath, fill, stroke, scol, ink_h=None, w=None, x=None, cx=None, y_top=None, cy=None, shadow=False):
    d = ImageDraw.Draw(img)
    if w:  # 가로 폭에 맞춘다(한글은 높이보다 폭이 안정적)
        lo, hi = 20, 400
        while lo < hi:
            m = (lo + hi + 1) // 2
            b = d.textbbox((0, 0), text, font=ImageFont.truetype(fpath, m), stroke_width=stroke)
            lo, hi = (m, hi) if b[2] - b[0] <= w else (lo, m - 1)
    else:
        lo, hi = 20, 300
        while lo < hi:
            m = (lo + hi + 1) // 2
            b = d.textbbox((0, 0), text, font=ImageFont.truetype(fpath, m), stroke_width=stroke)
            lo, hi = (m, hi) if b[3] - b[1] <= ink_h else (lo, m - 1)
    f = ImageFont.truetype(fpath, lo)
    b = d.textbbox((0, 0), text, font=f, stroke_width=stroke)
    tw, th = b[2] - b[0], b[3] - b[1]
    px = (cx - tw / 2 if cx is not None else x) - b[0]
    py = (cy - th / 2 if cy is not None else y_top) - b[1]
    if shadow:
        sh = Image.new('RGBA', img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((px + 3, py + 5), text, font=f, fill=(0, 0, 0, 110), stroke_width=stroke, stroke_fill=(0, 0, 0, 110))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
        d = ImageDraw.Draw(img)
    d.text((px, py), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=scol)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('json'); ap.add_argument('--out'); a = ap.parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(a.json), '..', '..', '..'))
    d = json.load(open(a.json)); vid = d['id']; total = d['dur']
    out = a.out or os.path.join(root, 'media/out', f'copy_{vid}.mp4')
    raw = os.path.join(root, 'media/out', f'raw_{vid}.mp4')
    tmp = tempfile.mkdtemp(prefix='kb_')
    items = []
    hd = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(hd)
    bd = d['header']['band']; dd.rectangle([0, bd['y0'], W, bd['y1']], fill=(0, 0, 0, 255))
    for ln in d['header']['title']:
        ink_line(hd, ln['text'], FONTS['black'], ln['color'], 3, '#000000', w=ln['w'], x=ln['x'], y_top=ln['y'])
    p = os.path.join(tmp, 'hd.png'); hd.save(p); items.append((p, 0, total))
    wm = d['watermark']; im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    col = tuple(int(wm['color'][i:i + 2], 16) for i in (1, 3, 5)) + (int(255 * wm['alpha']),)
    ink_line(im, wm['text'], FONTS['jua'], col, 0, col, w=wm['w'], x=wm['x'], y_top=wm['y'])
    p = os.path.join(tmp, 'wm.png'); im.save(p); items.append((p, 0, total))
    for j, t in enumerate(d['texts']):
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ink_line(im, t['text'], FONTS['blackhan'], t['color'], 4, '#1a1a1a', ink_h=t['ink_h'], cx=t['cx'], cy=t['cy'], shadow=True)
        p = os.path.join(tmp, f't{j:02d}.png'); im.save(p); items.append((p, t['t0'], t['t1']))
    voices = []
    for j, t in enumerate(d['texts']):
        if any(r[0] - 0.01 <= t['t0'] < r[1] for r in d['voice_over']['ranges']):
            f = os.path.join(tmp, f'v{j:02d}.aiff')
            subprocess.run(['say', '-v', 'Yuna', '-r', '215', '-o', f, t['text']], check=True)
            voices.append((f, t['t0'], t['t1']))
    cp = d.get('cover_patch'); inputs = ['-i', raw]; fc = []; last = '0:v'
    if cp and 'x' in cp:
        fc.append(f"[0:v]delogo=x={cp['x']}:y={cp['y']}:w={cp['w']}:h={cp['h']}:enable='between(t,{cp['t0']},{cp['t1']})'[vc]"); last = 'vc'
    for k, (p, t0, t1) in enumerate(items):
        inputs += ['-i', p]
        fc.append(f"[{last}][{k + 1}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1 - 0.034:.3f})'[v{k + 1}]"); last = f'v{k + 1}'
    n = len(items) + 1
    mute = '+'.join(f"between(t,{r[0]},{r[1]})" for r in d['voice_over']['ranges'])
    fc.append(f"[0:a]volume='if({mute},0,1)':eval=frame[a0]"); alab = ['[a0]']
    sdir = os.path.join(root, 'episodes/assets/sfx')
    for i, (f, t0, t1) in enumerate(voices):
        inputs += ['-i', f]; ms = int(t0 * 1000)
        fc.append(f"[{n}:a]aresample=44100,volume=3.0,atrim=0:{t1 - t0 + 0.3:.2f},adelay={ms}|{ms}[av{i}]"); alab.append(f'[av{i}]'); n += 1
    for i, s in enumerate(d['sfx']):
        m = s['match']; ms = int(s['t'] * 1000)
        inputs += ['-ss', str(m.get('from', 0)), '-t', str(s['dur']), '-i', os.path.join(sdir, m['file'])]
        fc.append(f"[{n}:a]aresample=44100,volume={s['gain_db']}dB,adelay={ms}|{ms}[as{i}]"); alab.append(f'[as{i}]'); n += 1
    fc.append(f"{''.join(alab)}amix=inputs={len(alab)}:normalize=0:duration=first[aout]")
    script = os.path.join(tmp, 'fc.txt'); open(script, 'w').write(';\n'.join(fc))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-/filter_complex', script, '-map', f'[{last}]', '-map', '[aout]',
                        '-t', f'{total:.3f}', '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', out],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-1800:])
    print(out)


main()
