"""한최순 5T8g59TbJCs(러시아 빼고 모두가 아는 진실) 따라 만들기. 편 전용 래퍼.
화면: 클립마다 선명한 직사각형(rect y0~y1, 1080 기준) + 같은 영상 확대 흐림 배경. 자막은 화면 약 55% 높이(cy≈1054) 가운데,
한 줄/두 줄 흰 글자(kind white), 분홍 번짐(pink), 노랑 번짐(yellow). 원본 소리는 쓰지 않고 배경음악 한 곡만 깐다.
JSON 키: clips[].rect[y0,y1], clips[].place(s,x,y 원본 좌상단 화면좌표), clips[].full(true면 rect 없이 꽉 채움),
texts[](t0,t1,text,kind), bgm(file,gain_db,offset), sfx[], overlays[](circle: t0,t1,cx,cy,r,w)
사용: python3 copy_gukppong_5T8g59TbJCs.py docs/ref-gukppong/sources/5T8g59TbJCs.json [--out ...]
"""
import argparse, json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_copy as bc

W, H, FPS = 1080, 1920, 30


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(' '.join(map(str, cmd))[:200] + '\n' + r.stderr[-1500:])


def fit_font(ink_h, path=bc.FONT_B):
    size = int(ink_h * 1.3)
    d = ImageDraw.Draw(Image.new('L', (10, 10)))
    for _ in range(30):
        f = ImageFont.truetype(path, size)
        b = d.textbbox((0, 0), '가', font=f)
        if abs(b[3] - b[1] - ink_h) <= 1:
            break
        size = max(8, int(size * ink_h / (b[3] - b[1])))
    return ImageFont.truetype(path, size)


def sub_png(t, path, ink=60, pitch=72):
    lines = t['text'].split('\n')
    f = fit_font(ink)
    cy = t.get('cy', 1054)
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    kind = t.get('kind', 'white')
    gl = {'pink': (255, 70, 140), 'yellow': (255, 230, 0)}.get(kind)
    fill = (255, 255, 255, 255) if kind != 'yellow' else (255, 246, 120, 255)
    pos = []
    d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        b = d.textbbox((0, 0), ln, font=f)
        x = (W - (b[2] - b[0])) // 2 - b[0]
        y = int(cy + (i - (len(lines) - 1) / 2) * pitch - (b[1] + b[3]) / 2)
        pos.append((x, y, ln))
    if gl:
        g = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        for x, y, ln in pos:
            gd.text((x, y), ln, font=f, fill=gl + (255,), stroke_width=6, stroke_fill=gl + (255,))
        im = Image.alpha_composite(im, g.filter(ImageFilter.GaussianBlur(11)))
    else:
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        for x, y, ln in pos:
            sd.text((x, y + 3), ln, font=f, fill=(0, 0, 0, 200), stroke_width=4, stroke_fill=(0, 0, 0, 200))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(3)))
    d = ImageDraw.Draw(im)
    for x, y, ln in pos:
        d.text((x, y), ln, font=f, fill=fill, stroke_width=1 if not gl else 0, stroke_fill=(30, 30, 30, 255))
    im.save(path)


def circle_png(o, path):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((o['cx'] - o['r'], o['cy'] - o['r'], o['cx'] + o['r'], o['cy'] + o['r']),
                               outline=(235, 40, 40, 255), width=o.get('w', 6))
    im.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('--out')
    a = ap.parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(a.json), '..', '..', '..'))
    os.chdir(root)
    d = json.load(open(a.json))
    ref = os.path.join(d['ref_dir'], d['id'] + '_hd.mp4')
    out = a.out or f"media/out/copy_{d['id']}.mp4"
    tmp = tempfile.mkdtemp(prefix='k5_')
    segs, changed = [], False
    clips = sorted(d['clips'], key=lambda c: c['ref_in'])
    for i, c in enumerate(clips):
        D = c['ref_out'] - c['ref_in']
        seg = os.path.join(tmp, f's{i}.mp4')
        if c.get('found') and c.get('src_file') and os.path.exists(c['src_file']):
            r0, r1 = (0, H) if c.get('full') else c['rect']
            if not c.get('place'):
                s = bc.measure_place(ref, c['src_file'], c['ref_in'] + 0.3, float(c['src_in']) + 0.3, (r0, r1))
                s2 = bc.measure_place(ref, c['src_file'], c['ref_out'] - 0.3, float(c['src_in']) + D - 0.3, (r0, r1))
                c['place'] = {'s': round((s[1] + s2[1]) / 2, 3), 'x': s[2], 'y': s[3], 'score': [round(s[0], 2), round(s2[0], 2)]}
                changed = True
            p = c['place']
            sc = p['s']
            fc = (f"[0:v]trim=start={c['src_in']}:duration={D},setpts=PTS-STARTPTS,fps={FPS},split[a][b];"
                  f"[a]scale=-2:{H},crop={W}:{H},gblur=sigma=30,eq=brightness=-0.18[bg];"
                  f"[b]scale=iw*{sc}:ih*{sc}:flags=lanczos,pad=w=iw+{2 * W}:h=ih+{2 * H}:x={W}:y={H}:color=black,"
                  f"crop={W}:{r1 - r0}:x={W - p['x']}:y={H + r0 - p['y']}[fg];"
                  f"[bg][fg]overlay=0:{r0},setsar=1,format=yuv420p[v]")
            vin = c['src_file']
        else:
            fc = (f"[0:v]trim=start={c['ref_in']}:duration={D},setpts=PTS-STARTPTS,fps={FPS},scale={W}:{H},hue=s=0,format=yuv420p[v]")
            vin = ref
        run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', vin, '-f', 'lavfi', '-t', str(D), '-i', 'anullsrc=r=44100:cl=stereo',
             '-filter_complex', fc, '-map', '[v]', '-map', '1:a', '-t', f'{D:.3f}', '-c:v', 'libx264', '-crf', '18', '-c:a', 'aac', seg])
        segs.append(seg)
    if changed:
        json.dump(d, open(a.json, 'w'), ensure_ascii=False, indent=1)
    lst = os.path.join(tmp, 'l.txt')
    open(lst, 'w').write(''.join(f"file '{s}'\n" for s in segs))
    base = os.path.join(tmp, 'base.mp4')
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', base])
    items = []
    for j, t in enumerate(d['texts']):
        p = os.path.join(tmp, f't{j:02d}.png')
        sub_png(t, p)
        items.append((p, t['t0'], t['t1']))
    for j, o in enumerate(d.get('overlays', [])):
        p = os.path.join(tmp, f'o{j:02d}.png')
        circle_png(o, p)
        items.append((p, o['t0'], o['t1']))
    # 겹치는 그림은 시각별로 한 장씩 합쳐 구간 목록을 만든다
    cuts = sorted({0.0, d['dur']} | {t for _, a0, a1 in items for t in (a0, a1)})
    blank = os.path.join(tmp, 'blank.png')
    Image.new('RGBA', (W, H), (0, 0, 0, 0)).save(blank)
    cl = os.path.join(tmp, 'ov.txt')
    last = blank
    with open(cl, 'w') as fh:
        for k in range(len(cuts) - 1):
            a0, a1 = cuts[k], cuts[k + 1]
            act = [p for p, s0, s1 in items if s0 <= a0 + 1e-6 and s1 >= a1 - 1e-6]
            if not act:
                last = blank
            else:
                im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                for p in act:
                    im.alpha_composite(Image.open(p))
                last = os.path.join(tmp, f'm{k}.png')
                im.save(last)
            fh.write(f"file '{last}'\nduration {a1 - a0:.4f}\n")
        fh.write(f"file '{last}'\n")
    ov = os.path.join(tmp, 'ov.mov')
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', cl, '-vf', f'fps={FPS},format=argb', '-c:v', 'qtrle', ov])
    inputs = ['-i', base, '-i', ov]
    fc = ['[0:v][1:v]overlay=0:0:format=auto:shortest=1[v]']
    ac = ['[0:a]volume=0[a0]']
    mix = ['[a0]']
    n = 2
    bg = d.get('bgm') or {}
    if bg.get('file') and os.path.exists(bg['file']):
        inputs += ['-stream_loop', '-1', '-i', bg['file']]
        ac.append(f"[{n}:a]atrim=start={bg.get('offset', 0)}:duration={d['dur']},asetpts=PTS-STARTPTS,volume={bg.get('gain_db', -14)}dB,"
                  f"aformat=channel_layouts=stereo,aresample=44100[bgm]")
        mix.append('[bgm]')
        n += 1
    for m, s in enumerate(d.get('sfx', [])):
        mt = s.get('match') or {}
        if not mt.get('file'):
            continue
        inputs += ['-i', os.path.join('episodes/assets/sfx', mt['file'])]
        ms = int(s['t'] * 1000)
        ac.append(f"[{n}:a]atrim=start={mt.get('from', 0)}:duration={s.get('dur', 0.3)},asetpts=PTS-STARTPTS,volume={s.get('gain_db', -10)}dB,"
                  f"aformat=channel_layouts=stereo,aresample=44100,adelay={ms}|{ms}[x{m}]")
        mix.append(f'[x{m}]')
        n += 1
    ac.append(''.join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=first[aout]")
    script = os.path.join(tmp, 'fc.txt')
    open(script, 'w').write(';\n'.join(fc + ac))
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-/filter_complex', script, '-map', '[v]', '-map', '[aout]',
         '-t', f"{d['dur']:.3f}", '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', out])
    print('wrote', out)


if __name__ == '__main__':
    main()
