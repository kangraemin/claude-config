"""컷스위치 dm1wTXvJcEE(외국인이 놀란 한국 조리도구 3가지, TOP3 모음) 따라 만들기.
배치: 위 0~394 검정 띠 + 제목 2줄(흰·노랑), 그 아래 원본을 가로로 꽉 채워 확대(clips[].place), 순위표(3위·2위·1위, 지금 순위는 초록),
      출처 줄(순위별 채널 이름), 자막(흰 외곽선/검정 박스 노랑·분홍·초록/괄호 속마음 코랄), 원본 아래쪽 자막을 가리는 모자이크(clips[].blur).
글자 그림은 이 파일 안 fit_png가 그린다(참고에서 잰 글자 상자에 가로세로를 맞춰 늘임).
사용: python3 copy_gukppong_dm1wTXvJcEE.py docs/ref-gukppong/sources/dm1wTXvJcEE.json [--out media/out/copy_dm1wTXvJcEE.mp4]
JSON 키: ref_dir, clips[](place{s0,x0,y0,s1,x1,y1}, blur[{x,y,w,h}], src_in, found), header{band_h,band_color,lines[](text,ink box,color)},
         rank_bar{labels[](text,x0,x1,y0,y1),rank_at[](t0,t1,active),color_on,color_off}, credits[](t0,t1,text,ink box), texts[](t0,t1,text,style,cy),
         sub_style{...}, sfx[], source_gain_db
"""
import argparse, json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_BH = os.path.expanduser('~/programming/vibecoding/쇼츠/assets/fonts_cand/BlackHanSans-Regular.ttf')
FONT_GM = os.path.expanduser('~/programming/vibecoding/쇼츠/assets/fonts_cand/GmarketSansTTFBold.ttf')
FONT_EB = os.path.expanduser('~/Library/Fonts/Pretendard-ExtraBold.otf')


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(' '.join(map(str, cmd))[:300] + '\n' + r.stderr[-1500:])
    return r.stdout


def hexc(s):
    s = s.lstrip('#')
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def glyph_mask(text, font_path, ink_h, xf=1.0):
    """글자 모양 마스크(L). 높이는 '가' 잉크 높이 ink_h에 맞추고 가로는 xf배."""
    f = ImageFont.truetype(font_path, 200)
    d = ImageDraw.Draw(Image.new('L', (10, 10)))
    b0 = d.textbbox((0, 0), '가', font=f)
    k = ink_h / (b0[3] - b0[1])
    f = ImageFont.truetype(font_path, max(8, int(200 * k)))
    b = d.textbbox((0, 0), text, font=f)
    m = Image.new('L', (b[2] - b[0] + 8, b[3] - b[1] + 8), 0)
    ImageDraw.Draw(m).text((4 - b[0], 4 - b[1]), text, font=f, fill=255)
    if xf != 1.0:
        m = m.resize((max(1, int(m.width * xf)), m.height), Image.LANCZOS)
    return m


def stroke_of(m, sw):
    if sw <= 0:
        return m
    out = m
    for _ in range(sw):
        out = out.filter(ImageFilter.MaxFilter(3))
    return out


def paste_text(img, mask, cx, cy, color, sw=0, swc=(0, 0, 0), shadow=0):
    """마스크를 (cx,cy) 가운데로 놓고 외곽선·색을 얹는다."""
    big = Image.new('L', (mask.width + 4 * sw + 8, mask.height + 4 * sw + 8), 0)
    big.paste(mask, (2 * sw + 4, 2 * sw + 4))
    x0, y0 = int(cx - big.width / 2), int(cy - big.height / 2)
    if shadow:
        sh = stroke_of(big, sw).filter(ImageFilter.GaussianBlur(shadow))
        img.paste((0, 0, 0, 150), (x0 + 1, y0 + 3), sh)
    if sw:
        img.paste(swc + (255,), (x0, y0), stroke_of(big, sw))
    img.paste(color + (255,), (x0, y0), big)


def fit_box_text(img, text, font, box, color, sw=0, swc=(0, 0, 0)):
    """참고에서 잰 잉크 상자(x0,y0,x1,y1)에 글자를 가로세로 맞춰 넣는다(외곽선 sw는 상자 안쪽)."""
    x0, y0, x1, y1 = box
    m = glyph_mask(text, font, 100)
    bb = m.getbbox()
    m = m.crop(bb)
    w, h = (x1 - x0) - 2 * sw, (y1 - y0) - 2 * sw
    m = m.resize((max(1, w), max(1, h)), Image.LANCZOS)
    paste_text(img, m, (x0 + x1) / 2, (y0 + y1) / 2, color, sw, swc)


def sub_png(t, st):
    """자막 한 장(RGBA, 전체 화면). style: white / box:<색> / thought."""
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    kind = t.get('style', 'white')
    cy = t.get('cy', st['cy'])
    if kind.startswith('box'):
        col = hexc(st['colors'][kind.split(':')[1]])
        m = glyph_mask(t['text'], FONT_BH, st['ink_h'], st['xf'])
        bb = m.getbbox(); m = m.crop(bb)
        bx0 = int(540 - m.width / 2 - st['pad_x']); bx1 = int(540 + m.width / 2 + st['pad_x'])
        d = ImageDraw.Draw(img)
        d.rectangle([bx0, int(cy - st['ink_h'] / 2 - st['pad_top']), bx1, int(cy + st['ink_h'] / 2 + st['pad_bot'])], fill=(0, 0, 0, 255))
        paste_text(img, m, 540, cy, col)
    elif kind == 'thought':
        m = glyph_mask(t['text'], FONT_BH, st['ink_h'], st['xf'])
        m = m.crop(m.getbbox())
        paste_text(img, m, 540, cy, hexc(st['colors']['thought']), sw=st['thought_sw'], swc=(20, 6, 6))
    else:
        m = glyph_mask(t['text'], FONT_BH, st['ink_h'], st['xf'])
        m = m.crop(m.getbbox())
        paste_text(img, m, 540, cy, (255, 255, 255), sw=st['white_sw'], swc=(0, 0, 0), shadow=2)
    return img


def header_png(hd):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle([0, 0, W, hd['band_h'] - 1], fill=hexc(hd['band_color']) + (255,))
    for l in hd['lines']:
        fit_box_text(img, l['text'], FONT_BH, (l['x0'], l['y0'], l['x1'], l['y1']), hexc(l['color']), sw=0)
    return img


def rank_png(rb, active):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    for i, l in enumerate(rb['labels']):
        on = (3 - i) == active
        sw = rb.get('sw', 5)
        fit_box_text(img, l['text'], FONT_BH, (l['x0'] - sw, l['y0'] - sw, l['x1'] + sw, l['y1'] + sw),
                     hexc(rb['color_on'] if on else rb['color_off']), sw=sw)
    return img


def credit_png(c, cs):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    m = glyph_mask(c['text'], FONT_GM, cs['ink_h'], cs['xf'])
    m = m.crop(m.getbbox())
    paste_text(img, m, 540, cs['cy'], (255, 255, 255), sw=cs['sw'], swc=(0, 0, 0))
    return img


def segment(c, i, d, tmp, src_root):
    D = c['ref_out'] - c['ref_in']
    seg = os.path.join(tmp, f's{i:02d}.mp4')
    gain = d.get('source_gain_db', 0)
    p = c['place']
    sc = f"({p['s0']}+({p['s1']}-({p['s0']}))*t/{D:.3f})"
    x = f"{p['x0']}+({p['x1']}-({p['x0']}))*t/{D:.3f}"
    y = f"{p['y0']}+({p['y1']}-({p['y0']}))*t/{D:.3f}"
    src = os.path.join(src_root, c['src_file'])
    if abs(p['s1'] - p['s0']) / p['s0'] < 0.015:  # 확대 변화가 작으면 고정 배율(빠름)
        sm = (p['s0'] + p['s1']) / 2
        scale_f = f"scale=w=trunc(iw*{sm:.4f}):h=trunc(ih*{sm:.4f}):flags=bicubic"
    else:
        scale_f = f"scale=w='iw*{sc}':h='ih*{sc}':eval=frame:flags=bicubic"
    chain = (f"[0:v]trim=start={c['src_in']:.3f}:duration={D:.3f},setpts=PTS-STARTPTS,fps={FPS},"
             f"{scale_f}[fg];"
             f"color=c=black:s={W}x{H}:r={FPS}:d={D:.3f}[bg];[bg][fg]overlay=x='{x}':y='{y}':eval=frame:shortest=1[v0]")
    last = 'v0'
    for k, b in enumerate(c.get('blur', [])):
        chain += (f";[{last}]split[ba{k}][bb{k}];[bb{k}]crop={b['w']}:{b['h']}:{b['x']}:{b['y']},scale={max(2, b['w'] // 45)}:{max(2, b['h'] // 45)},"
                  f"scale={b['w']}:{b['h']}:flags=neighbor,boxblur=14[bc{k}];[ba{k}][bc{k}]overlay={b['x']}:{b['y']}[vb{k}]")
        last = f'vb{k}'
    chain += f";[{last}]format=yuv420p[v]"
    if c.get('audio_ref'):  # 원본 소리를 못 찾은 컷: 참고 소리를 그대로(JSON clips[].audio_ref=true)
        ref = os.path.join(src_root, d['ref_dir'], d['id'] + '.mp4')
        chain += (f";[1:a]atrim=start={c['ref_in']:.3f}:duration={D:.3f},asetpts=PTS-STARTPTS,"
                  f"aresample=44100,aformat=channel_layouts=stereo[a]")
        ains = ['-i', ref]
    else:
        chain += (f";[0:a]atrim=start={c['src_in']:.3f}:duration={D:.3f},asetpts=PTS-STARTPTS,volume={gain}dB,"
                  f"aresample=44100,aformat=channel_layouts=stereo[a]")
        ains = []
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', src, *ains, '-filter_complex', chain, '-map', '[v]', '-map', '[a]', '-r', str(FPS),
         '-c:v', 'libx264', '-crf', '17', '-c:a', 'aac', '-b:a', '192k', seg])
    return seg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('--out')
    a = ap.parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(a.json), '..', '..', '..'))
    os.chdir(root)
    d = json.load(open(a.json))
    out = a.out or f"media/out/copy_{d['id']}.mp4"
    tmp = tempfile.mkdtemp(prefix='dm_')
    segs = [segment(c, i, d, tmp, root) for i, c in enumerate(sorted(d['clips'], key=lambda c: c['ref_in']))]
    lst = os.path.join(tmp, 'l.txt')
    open(lst, 'w').write(''.join(f"file '{s}'\n" for s in segs))
    base = os.path.join(tmp, 'base.mp4')
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p',
         '-c:a', 'aac', '-b:a', '192k', base])
    # 덧그림: 구간마다 한 장으로 합쳐 이어 붙인다(겹침 필터 1개)
    dur = d['dur']
    layers = []  # (t0,t1,Image)
    layers.append((0, dur, header_png(d['header'])))
    for r in d['rank_bar']['rank_at']:
        layers.append((r['t0'], r['t1'], rank_png(d['rank_bar'], r['active'])))
    for c in d['credits']:
        layers.append((c['t0'], c['t1'], credit_png(c, d['credit_style'])))
    for t in d['texts']:
        layers.append((t['t0'], t['t1'], sub_png(t, d['sub_style'])))
    cuts = sorted({0.0, dur} | {round(l[0], 3) for l in layers} | {round(l[1], 3) for l in layers})
    cuts = [c for c in cuts if 0 <= c <= dur]
    lines = []
    for i in range(len(cuts) - 1):
        t0, t1 = cuts[i], cuts[i + 1]
        mid = (t0 + t1) / 2
        comp = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        for (l0, l1, im) in layers:
            if l0 <= mid < l1:
                comp = Image.alpha_composite(comp, im)
        p = os.path.join(tmp, f'ov{i:03d}.png')
        comp.save(p)
        lines.append(f"file '{p}'\nduration {t1 - t0:.4f}\n")
    lines.append(f"file '{p}'\n")
    ovl = os.path.join(tmp, 'ov.txt')
    open(ovl, 'w').write(''.join(lines))
    inputs = ['-i', base, '-f', 'concat', '-safe', '0', '-i', ovl]
    sfx = d.get('sfx', [])
    ac = ['[0:a]anull[a0]']
    mix = ['[a0]']
    for m, s in enumerate(sfx):
        mt = s['match']
        inputs += ['-i', os.path.join('episodes/assets/sfx', mt['file'])]
        ms = int(s['t'] * 1000)
        ac.append(f"[{2 + m}:a]atrim=start={mt.get('from', 0)}:duration={s.get('dur', 0.3)},asetpts=PTS-STARTPTS,volume={mt.get('gain_db', -12)}dB,"
                  f"aformat=channel_layouts=stereo,aresample=44100,adelay={ms}|{ms}[x{m}]")
        mix.append(f'[x{m}]')
    ac.append(''.join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=first[aout]")
    fc = ['[1:v]format=rgba,fps=30[ov];[0:v][ov]overlay=0:0:shortest=0[vout]'] + ac
    script = os.path.join(tmp, 'fc.txt')
    open(script, 'w').write(';\n'.join(fc))
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-/filter_complex', script, '-map', '[vout]', '-map', '[aout]',
         '-t', f'{dur:.3f}', '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', out])
    print('wrote', out)


if __name__ == '__main__':
    main()
