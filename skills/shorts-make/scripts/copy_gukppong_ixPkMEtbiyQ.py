"""한최순 ixPkMEtbiyQ(윤성빈 금메달) 따라 만들기. build_copy.py의 글자 그림 도구를 쓰는 얇은 래퍼.
배치: 흐린 확대 배경 + 선명한 원본 직사각형(place), 초록 부채꼴 자막(kind green)/흰 자막(kind white), 베이지 카드(card).
사용: python3 copy_gukppong_ixPkMEtbiyQ.py docs/ref-gukppong/sources/ixPkMEtbiyQ.json [--out media/out/copy_ixPkMEtbiyQ.mp4]
JSON 키: clips[].place(s0,x0,y0,s1,x1,y1), clips[].audio_src_file, texts[](t0,t1,text,kind,cy,ink_h?), card(t0,t1,text,bg), sfx[], source_gain_db, intro_gain_db
"""
import argparse, json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_copy as bc

W, H, FPS = 1080, 1920, 30
BAND_Y, BAND_H = 860, 400
FONT_PATH = bc.FONT_B


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(' '.join(map(str, cmd))[:200] + '\n' + r.stderr[-1500:])


def fit_font(text, ink_h, path=FONT_PATH):
    size = int(ink_h * 1.3)
    d = ImageDraw.Draw(Image.new('L', (10, 10)))
    for _ in range(30):
        f = ImageFont.truetype(path, size)
        b = d.textbbox((0, 0), '가', font=f)
        h = b[3] - b[1]
        if abs(h - ink_h) <= 1:
            break
        size = max(8, int(size * ink_h / h))
    return ImageFont.truetype(path, size)


def sub_png(t, path, stroke_scale=1.0):
    green = t.get('kind', 'green') == 'green'
    ink = t.get('ink_h', 62 if green else 56)
    f = fit_font(t['text'], ink)
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    b = d.textbbox((0, 0), t['text'], font=f)
    x = (W - (b[2] - b[0])) // 2 - b[0]
    y = int(t['cy'] - (b[1] + b[3]) / 2)
    if green:
        d.text((x, y), t['text'], font=f, fill=(46, 255, 46, 255), stroke_width=int(6 * stroke_scale), stroke_fill=(40, 235, 40, 255))
        d.text((x, y), t['text'], font=f, fill=(46, 255, 46, 255), stroke_width=int(3 * stroke_scale), stroke_fill=(0, 12, 0, 255))
        d.text((x, y), t['text'], font=f, fill=(60, 255, 60, 255))
    else:
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ds = ImageDraw.Draw(sh)
        ds.text((x, y + 4), t['text'], font=f, fill=(0, 0, 0, 190), stroke_width=5, stroke_fill=(0, 0, 0, 190))
        sh = sh.filter(ImageFilter.GaussianBlur(4))
        im = Image.alpha_composite(im, sh)
        d = ImageDraw.Draw(im)
        d.text((x, y), t['text'], font=f, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(40, 40, 40, 255))
    im.crop((0, BAND_Y, W, BAND_Y + BAND_H)).save(path)


def card_png(c, path):
    bg = c.get('bg', '#e8d3a4').lstrip('#')
    col = tuple(int(bg[i:i + 2], 16) for i in (0, 2, 4))
    im = Image.new('RGB', (W, H), col)
    d = ImageDraw.Draw(im)
    cx, cy, r = 540, 845, 162
    d.pieslice((cx - r, cy - r, cx + r, cy + r), 0, 180, fill=(70, 90, 100))
    d.pieslice((cx - r, cy - r, cx + r, cy + r), 180, 360, fill=(180, 84, 48))
    d.ellipse((cx - r, cy - r // 2, cx, cy + r // 2), fill=(180, 84, 48))
    d.ellipse((cx, cy - r // 2, cx + r, cy + r // 2), fill=(70, 90, 100))
    f = fit_font(c['text'], c.get('ink_h', 92))
    b = d.textbbox((0, 0), c['text'], font=f)
    d.text(((W - (b[2] - b[0])) // 2 - b[0], 1134 - (b[1] + b[3]) // 2), c['text'], font=f, fill=(58, 40, 26))
    # 색 어긋남(글리치): 붉은/푸른 복사본을 살짝 비껴 얹는다
    im.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('--out')
    ap.add_argument('--cache', help='구간 영상 임시폴더(있으면 다시 안 만듦, 자막만 고칠 때)')
    a = ap.parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(a.json), '..', '..', '..'))
    os.chdir(root)
    d = json.load(open(a.json))
    ref = os.path.join(d['ref_dir'], d['id'] + '_hd.mp4')
    out = a.out or f"media/out/copy_{d['id']}.mp4"
    tmp = a.cache or tempfile.mkdtemp(prefix='ix_')
    os.makedirs(tmp, exist_ok=True)
    segs = []
    for i, c in enumerate(d['clips']):
        D = c['ref_out'] - c['ref_in']
        seg = os.path.join(tmp, f's{i}.mp4')
        if a.cache and os.path.exists(seg):
            segs.append(seg)
            continue
        gain = d.get('intro_gain_db', 0) if i == 0 else d.get('source_gain_db', 0)
        if c.get('found', True):
            p = c['place']
            x = f"{p['x0']}+({p['x1']}-({p['x0']}))*t/{D:.3f}"
            y = f"{p['y0']}+({p['y1']}-({p['y0']}))*t/{D:.3f}"
            s = (p['s0'] + p['s1']) / 2
            fc = (f"[0:v]trim=start={c['src_in']}:duration={D},setpts=PTS-STARTPTS,fps={FPS},split[a][b];"
                  f"[a]scale=-2:{H},crop={W}:{H},gblur=sigma=28,eq=brightness=-0.05[bg];"
                  f"[b]scale=iw*{s}:ih*{s}:flags=lanczos[fg];"
                  f"[bg][fg]overlay=x='{x}':y='{y}':eval=frame,format=yuv420p[v]")
            vin = c['src_file']
        else:
            fc = (f"[0:v]trim=start={c['ref_in']}:duration={D},setpts=PTS-STARTPTS,fps={FPS},scale={W}:{H},hue=s=0,"
                  f"gblur=sigma=20,eq=brightness=-0.15,format=yuv420p[v]")
            vin = ref
        asrc = c.get('audio_src_file', c['src_file'])
        ain = c.get('audio_in', c['src_in'])
        fc += (f";[1:a]atrim=start={ain}:duration={D},asetpts=PTS-STARTPTS,volume={gain}dB,"
               f"aresample=44100,aformat=channel_layouts=stereo[a]")
        run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', vin, '-i', asrc, '-filter_complex', fc, '-map', '[v]', '-map', '[a]',
             '-c:v', 'libx264', '-crf', '18', '-c:a', 'aac', '-b:a', '192k', seg])
        segs.append(seg)
    lst = os.path.join(tmp, 'l.txt')
    open(lst, 'w').write(''.join(f"file '{s}'\n" for s in segs))
    base = os.path.join(tmp, 'base.mp4')
    if not (a.cache and os.path.exists(base)):
        run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', base])
    items = []
    cp = os.path.join(tmp, 'card.png')
    card_png(d['card'], cp)
    for j, t in enumerate(d['texts']):
        p = os.path.join(tmp, f't{j:02d}.png')
        sub_png(t, p)
        items.append((p, t['t0'], t['t1']))
    # 자막·카드를 한 줄짜리 투명 영상으로 만들어 한 번만 얹는다(겹치기 40번 연결은 너무 느림)
    blank = os.path.join(tmp, 'blank.png')
    Image.new('RGBA', (W, BAND_H), (0, 0, 0, 0)).save(blank)
    ls, cur = [], 0.0
    for p, t0, t1 in sorted(items, key=lambda z: z[1]):
        if t0 > cur + 1e-3:
            ls.append((blank, t0 - cur))
        t0 = max(t0, cur)
        if t1 > t0:
            ls.append((p, t1 - t0))
            cur = t1
    ls.append((blank, max(0.1, d['dur'] - cur + 0.5)))
    cl = os.path.join(tmp, 'ov.txt')
    with open(cl, 'w') as fh:
        for p, du in ls:
            fh.write(f"file '{p}'\nduration {du:.4f}\n")
        fh.write(f"file '{ls[-1][0]}'\n")
    ov = os.path.join(tmp, 'ov.mov')
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', cl, '-vf', f'fps={FPS},format=argb',
         '-c:v', 'qtrle', ov])
    c0, c1 = d['card']['t0'], d['card']['t1']
    vid = os.path.join(tmp, 'v_over.mp4')
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', base, '-i', ov, '-loop', '1', '-i', cp, '-filter_complex',
         f"[0:v][1:v]overlay=0:{BAND_Y}:format=auto[vb];[vb][2:v]overlay=0:0:enable='between(t,{c0:.3f},{c1:.3f})'[o]",
         '-map', '[o]', '-t', f"{d['dur']:.3f}", '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', vid])
    # 소리: 원본 + 효과음(adelay로 시각에 맞춤). 영상과 따로 만들어 마지막에 합친다
    sfx = d.get('sfx', [])
    ai = ['-i', base]
    ac = ['[0:a]anull[a0]']
    mix = ['[a0]']
    for m, s_ in enumerate(sfx):
        mt = s_['match']
        ai += ['-i', os.path.join('episodes/assets/sfx', mt['file'])]
        ms = int(s_['t'] * 1000)
        ac.append(f"[{1 + m}:a]atrim=start={mt.get('from', 0)}:duration={s_.get('dur', 0.3)},asetpts=PTS-STARTPTS,volume={mt.get('gain_db', -12)}dB,"
                  f"aformat=channel_layouts=stereo,aresample=44100,adelay={ms}|{ms}[x{m}]")
        mix.append(f'[x{m}]')
    ac.append(''.join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=first[aout]")
    aud = os.path.join(tmp, 'aud.m4a')
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *ai, '-filter_complex', ';'.join(ac), '-map', '[aout]',
         '-t', f"{d['dur']:.3f}", '-c:a', 'aac', '-b:a', '192k', aud])
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', vid, '-i', aud, '-map', '0:v', '-map', '1:a', '-c', 'copy', '-movflags', '+faststart', out])
    print('wrote', out)


if __name__ == '__main__':
    main()
