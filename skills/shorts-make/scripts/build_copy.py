"""비교 3종 중 3번: 원본 클립(2번 재료)에 참고 영상에서 잰 편집을 그대로 얹는다.
1 참고 영상 / 2 원본만(build_raw.py) / 3 이것. 3이 1과 같아질수록 우리가 편집자의 일을 다 알아낸 것이다.

사용: python3 build_copy.py docs/ref-<채널>/sources/<ID>.json (참고 영상은 JSON ref_dir 또는 media/ref-<채널>/) [--out media/out/copy_<ID>.mp4]
JSON(BRIEF.md 형식)에서 쓰는 것:
- clips[]: src_file·src_in·src_out·speed. 화면 배치(place)가 없으면 참고 프레임과 원본을 맞대어 스스로 잰다
  (확대 1.3~1.8배, 시작·끝 두 점 → 천천히 줌인도 재현). 못 찾은 컷은 참고 구간을 흑백으로 넣는다.
- header: band(y0,y1,fill), box(text,x,y,w,h,fill,color), title[](text,x,y,w,h,color,part{text,color})
- list: x, y_first_center, line_gap, height, colors{r1..}, items{r1: "저스틴비버"}, fill_times(clip 시작에 채움)
- texts[]: t0,t1,text,x,y,w,h,color,box("검정"류면 검정 박스),stroke,glow,anim("깜빡")
- sfx[]: t, dur, match.file(episodes/assets/sfx 기준)·from(파일 안 시작 초), gain_db
- bgm: file, offset, start, end, gain_db
- source_gain_db: 원본 소리 음량(참고에서 원본을 몇 dB 낮췄는지, 기본 -3)
"""
import argparse, json, os, re, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
FONT = os.path.expanduser('~/Library/Fonts/Pretendard-Black.otf')
FONT_B = os.path.expanduser('~/Library/Fonts/Pretendard-ExtraBold.otf')


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(' '.join(map(str, cmd))[:300] + '\n' + r.stderr[-1500:])
    return r.stdout


def hexc(s, default='#ffffff'):
    m = re.search(r'#[0-9a-fA-F]{6}', str(s or ''))
    return m.group(0) if m else default


def font_for(text, h, w=None, path=FONT):
    """글자 잉크 높이가 h(박스면 박스 안 글자 높이)가 되는 크기, 폭 w를 넘지 않게."""
    d = ImageDraw.Draw(Image.new('L', (10, 10)))
    size = max(10, int(h * 1.25))
    for _ in range(40):
        f = ImageFont.truetype(path, size)
        b = d.textbbox((0, 0), text, font=f)
        ih, iw = b[3] - b[1], b[2] - b[0]
        if ih <= h and (not w or iw <= w):
            return f
        size -= max(1, size // 30)
    return ImageFont.truetype(path, size)


def frame_gray(path, t):
    out = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', str(max(0, t)), '-i', path, '-frames:v', '1',
                          '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True).stdout
    p = run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=width,height', '-of', 'csv=p=0',
             path]).strip().split(',')
    w, h = int(p[0]), int(p[1])
    return np.frombuffer(out, np.uint8)[:w * h].reshape(h, w).astype(np.float32)


def measure_place(ref, src, ref_t, src_t, area):
    import cv2
    R = frame_gray(ref, ref_t)
    if R.shape[1] != W:
        R = cv2.resize(R, (W, H))
    S = frame_gray(src, src_t)
    y0 = area[0] + 150
    tpl = R[y0:y0 + 700, 280:800]
    best = None
    for sc in np.arange(1.0, 1.9, 0.02) * (W / S.shape[1]):
        Ss = cv2.resize(S, None, fx=sc, fy=sc)
        if Ss.shape[0] < tpl.shape[0] or Ss.shape[1] < tpl.shape[1]:
            continue
        m = cv2.matchTemplate(Ss, tpl, cv2.TM_CCOEFF_NORMED)
        _, v, _, loc = cv2.minMaxLoc(m)
        if not best or v > best[0]:
            best = (v, sc, 280 - loc[0], y0 - loc[1])
    return best  # score, scale(원본 픽셀→화면), 원본 좌상단 x, y


def text_png(t, path):
    txt = t['text']
    x, y, w, h = t.get('x'), t.get('y'), t.get('w'), t.get('h')
    boxed = bool(t.get('box')) and '없' not in str(t.get('box'))
    color = hexc(t.get('color'), '#ffffff')
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if h is None:
        h = 74
    pad_y = 20 if boxed else 0
    pad_x = 21 if boxed else 0
    ink_h = int(h * 0.74) if boxed else int(h * 0.80)
    f = font_for(txt, ink_h, (w - 2 * pad_x) if w else W - 80)
    b = d.textbbox((0, 0), txt, font=f)
    tw, th = b[2] - b[0], b[3] - b[1]
    if x is None:
        x = (W - tw) // 2 - pad_x
    if y is None:
        y = 800
    bw = w or tw + 2 * pad_x
    bh = h
    tx = x + (bw - tw) // 2 - b[0]
    ty = y + (bh - th) // 2 - b[1]
    if boxed:
        d.rectangle([x, y, x + bw, y + bh], fill=(0, 0, 0, 255 if '반투명' not in str(t.get('box')) else 170))
    if t.get('glow'):
        g = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((tx, ty), txt, font=f, fill=hexc(t['glow'], '#d6285f'),
                               stroke_width=10, stroke_fill=hexc(t['glow'], '#d6285f'))
        img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(12)))
        d = ImageDraw.Draw(img)
    sw = 0
    sc = '#000000'
    if t.get('stroke'):
        m = re.search(r'(\d+)\s*(?:~\s*\d+\s*)?px', str(t['stroke']))
        sw = int(m.group(1)) if m else 4
        sc = hexc(t['stroke'], '#e0306a' if '분홍' in str(t['stroke']) else '#000000')
    elif not boxed:
        sw = 4
    d.text((tx, ty), txt, font=f, fill=color, stroke_width=sw, stroke_fill=sc)
    img.save(path)


def header_png(hd, path):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    band = hd.get('band', {})
    d.rectangle([0, band.get('y0', 0), W, band.get('y1', 528)], fill=hexc(band.get('fill'), '#000000'))
    bx = hd.get('box')
    if bx:
        d.rectangle([bx['x'], bx['y'], bx['x'] + bx['w'], bx['y'] + bx['h']], fill=hexc(bx.get('fill'), '#ffffff'))
        f = font_for(bx['text'], int(bx['h'] * 0.68), bx['w'] - 24, FONT_B)
        b = d.textbbox((0, 0), bx['text'], font=f)
        d.text((bx['x'] + (bx['w'] - (b[2] - b[0])) // 2 - b[0], bx['y'] + (bx['h'] - (b[3] - b[1])) // 2 - b[1]),
               bx['text'], font=f, fill=hexc(bx.get('color'), '#000000'))
    from text_styles import FONTS
    for ln in hd.get('title', []):  # 동물사전 제목 = 지마켓 산스 Bold + 같은 색 2% 테두리(글자 맞대기 점수 1위). x,y,w,h는 잉크 범위
        size = 20
        while size < 200:
            f = ImageFont.truetype(FONTS['gmarket'], size)
            sw = max(1, round(size * 0.02))
            b = d.textbbox((0, 0), ln['text'], font=f, stroke_width=sw)
            if b[3] - b[1] >= ln['h'] or b[2] - b[0] >= ln['w']:
                break
            size += 1
        x = ln['x'] - b[0]
        y = ln['y'] - b[1]
        part = ln.get('part')
        if ln.get('parts'):  # 새 키: 색이 셋 이상인 제목 줄 [[글자, 색], ...] (글자를 이어 붙인 것이 text와 같아야 함)
            px = x
            for ptxt, pcol in ln['parts']:
                d.text((px, y), ptxt, font=f, fill=hexc(pcol), stroke_width=sw, stroke_fill=hexc(pcol))
                px += d.textlength(ptxt, font=f)
        elif part and part['text'] in ln['text']:
            head = ln['text'][:ln['text'].index(part['text'])]
            d.text((x, y), head, font=f, fill=hexc(ln.get('color')), stroke_width=sw, stroke_fill=hexc(ln.get('color')))
            px = x + d.textlength(head, font=f)
            pc = hexc(part.get('color'), '#f21613')
            d.text((px, y), part['text'], font=f, fill=pc, stroke_width=sw, stroke_fill=pc)
        else:
            d.text((x, y), ln['text'], font=f, fill=hexc(ln.get('color')), stroke_width=sw, stroke_fill=hexc(ln.get('color')))
    img.save(path)


LIST_GRAD = {  # 채워진(지난) 순위의 왼→오 색(참고 36.5초 프레임에서 잼, 앵무새 편)
    1: ('#f59a8a', '#fbb4a8'), 2: ('#e9ae95', '#f9d1c3'), 3: ('#e5df9b', '#f5e6ac'), 4: ('#9bd8c0', '#bbe1ee'),
    5: ('#94d0de', '#bce2ee'), 6: ('#a5b4ee', '#bbccef'), 7: ('#b0a8ee', '#c3c2f3')}


LIST_CUR = {1: '#ff8a80', 2: '#f9bea6', 3: '#f2e464', 4: '#8ee0c0', 5: '#8cd8ee', 6: '#98aaf5', 7: '#a59ef8'}


def _hx(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def list_png(ls, n, filled, path, cur=None):
    """동물사전 순위 목록. 지마켓 산스 Bold 기울임.
    - 지금 순위(cur): 단색 + 두꺼운 검정 테두리
    - 지난 순위: 왼→오 그라데이션 + 얇은 회색 테두리 + 오른쪽 아래 회색 그림자
    - 빈 번호: 흰→연회색 + 얇은 회색 테두리 + 그림자"""
    from text_styles import FONTS
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    items = ls.get('items', {})
    d0 = ImageDraw.Draw(Image.new('L', (8, 8)))
    size = 40
    while size < 90:  # '1. 저스틴비버'(테두리 포함) 폭이 참고와 같게: 기울이기 전 약 300px
        f = ImageFont.truetype(FONTS['gmarket'], size)
        b = d0.textbbox((0, 0), '1. 저스틴비버', font=f, stroke_width=5)
        if b[2] - b[0] >= ls.get('ref_width', 312):
            break
        size += 1
    for r in range(1, n + 1):
        cy = ls['y_first_center'] + (r - 1) * ls['line_gap']
        s = f'{r}.' + (f' {items.get(f"r{r}", "")}' if r in filled else '')
        b = d0.textbbox((0, 0), s, font=f)
        x, y = ls['x'] - b[0], cy - (b[1] + b[3]) // 2
        layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        mask = Image.new('L', (W, H), 0)
        ImageDraw.Draw(mask).text((x, y), s, font=f, fill=255)
        if r == cur:
            sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(sh).text((x + 3, y + 4), s, font=f, fill=(60, 60, 60, 150), stroke_width=5, stroke_fill=(60, 60, 60, 150))
            layer = Image.alpha_composite(layer, sh.filter(ImageFilter.GaussianBlur(2)))
            ImageDraw.Draw(layer).text((x, y), s, font=f, fill=(0, 0, 0, 255), stroke_width=5, stroke_fill=(0, 0, 0, 255))
            c = _hx(LIST_CUR.get(r) or hexc(ls.get('colors', {}).get(f'r{r}')))
            bb = ImageDraw.Draw(mask).textbbox((x, y), s, font=f)
            grad = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(grad)
            for yy in range(bb[1], bb[3] + 1):  # 위쪽이 살짝 밝다
                k = 0.3 * (1 - (yy - bb[1]) / max(1, bb[3] - bb[1]))
                gd.line([(bb[0], yy), (bb[2], yy)], fill=tuple(int(c[i] + (255 - c[i]) * k) for i in range(3)) + (255,))
            layer.paste(grad, (0, 0), mask)
        else:
            sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(sh).text((x + 3, y + 4), s, font=f, fill=(70, 70, 70, 170), stroke_width=2, stroke_fill=(70, 70, 70, 170))
            layer = Image.alpha_composite(layer, sh.filter(ImageFilter.GaussianBlur(1.5)))
            ImageDraw.Draw(layer).text((x, y), s, font=f, fill=(90, 90, 90, 200), stroke_width=2, stroke_fill=(90, 90, 90, 200))
            bb = ImageDraw.Draw(mask).textbbox((x, y), s, font=f)
            grad = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(grad)
            if r in filled:
                c0, c1 = map(_hx, LIST_GRAD.get(r, ('#ffffff', '#ffffff')))
                for xx in range(bb[0], bb[2] + 1):
                    k = (xx - bb[0]) / max(1, bb[2] - bb[0])
                    gd.line([(xx, bb[1]), (xx, bb[3])], fill=tuple(int(c0[i] + (c1[i] - c0[i]) * k) for i in range(3)) + (255,))
            else:
                for yy in range(bb[1], bb[3] + 1):
                    k = (yy - bb[1]) / max(1, bb[3] - bb[1])
                    v = int(255 - 45 * k)
                    gd.line([(bb[0], yy), (bb[2], yy)], fill=(v, v, v, 255))
            layer.paste(grad, (0, 0), mask)
        if ls.get('italic', True):  # 기울임(약 12도)
            layer = layer.transform(layer.size, Image.AFFINE, (1, 0.21, -0.21 * cy, 0, 1, 0), Image.BICUBIC)
        img = Image.alpha_composite(img, layer)
    img.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('--out')
    a = ap.parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(a.json), '..', '..', '..'))
    d = json.load(open(a.json))
    vid = d['id']
    ref = next((os.path.join(root, d.get('ref_dir') or 'media/' + os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(a.json)))), vid + e) for e in ('_hd.mp4', '.mp4', '.webm')
                if os.path.exists(os.path.join(root, d.get('ref_dir') or 'media/' + os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(a.json)))), vid + e))))
    out = a.out or os.path.join(root, 'media/out', f'copy_{vid}.mp4')
    tmp = tempfile.mkdtemp(prefix='copy_')
    va = d.get('video_area', {})
    area = (va.get('y0', 0), va.get('y1', H))
    clips = sorted(d['clips'], key=lambda c: c['ref_in'])
    parts = []
    changed = False
    # 1차: 컷마다 화면 배치를 잰다. 약하게 맞은 컷은 잘 맞은 컷들의 가장 흔한 배치를 빌린다.
    for c in clips:
        src = c.get('src_file')
        src = src if not src or os.path.isabs(src) else os.path.join(root, src)
        if c.get('found') and src and os.path.exists(src) and not c.get('place'):
            sp = float(c.get('speed') or 1)
            dur = c['ref_out'] - c['ref_in']
            a0 = measure_place(ref, src, c['ref_in'] + 0.25, float(c['src_in']) + 0.25 * sp, area)
            a1 = measure_place(ref, src, c['ref_out'] - 0.25, float(c['src_in']) + (dur - 0.25) * sp, area)
            c['place'] = {'s0': round(a0[1], 3), 'x0': a0[2], 'y0': a0[3], 's1': round(a1[1], 3), 'x1': a1[2],
                          'y1': a1[3], 'score': [round(a0[0], 2), round(a1[0], 2)]}
            changed = True
    good = [c['place'] for c in clips if c.get('place') and min(c['place'].get('score', [1])) >= 0.7]
    for c in clips:
        pl = c.get('place')
        if pl and min(pl.get('score', [1])) < 0.7 and good and not pl.get('fixed'):
            from collections import Counter
            s0, x0, y0 = Counter((g['s0'], g['x0'] // 10 * 10, g['y0'] // 10 * 10) for g in good).most_common(1)[0][0]
            pl.update(s0=s0, s1=s0, x0=x0, x1=x0, y0=y0, y1=y0, borrowed=True)
    for i, c in enumerate(clips):
        p = os.path.join(tmp, f'{i:02d}.mp4')
        dur = c['ref_out'] - c['ref_in']
        src = c.get('src_file')
        if src and not os.path.isabs(src):
            src = os.path.join(root, src)
        if c.get('found') and src and os.path.exists(src):
            sp = float(c.get('speed') or 1)
            s_in = float(c['src_in'])
            pl = c['place']
            # 원본 픽셀→화면: 배율 s(t), 원본 좌상단 화면좌표 x(t), y(t), t는 0..dur 선형
            s0, s1, x0, x1, y0, y1 = pl['s0'], pl['s1'], pl['x0'], pl['x1'], pl['y0'], pl['y1']
            k = f'(t/{dur:.3f})'
            big = max(s0, s1)
            vf = (f'setpts=PTS/{sp},' if sp != 1 else '') + \
                 f"scale=w='trunc(iw*({s0}+({s1}-{s0})*{k})/2)*2':h=-2:eval=frame," \
                 f"pad=w=iw+{W * 2}:h=ih+{H * 2}:x={W}:y={H}:color=black," \
                 f"crop={W}:{H}:x='{W}-({x0}+({x1}-{x0})*{k})':y='{H}-({y0}+({y1}-{y0})*{k})'," \
                 f'setsar=1,fps={FPS},format=yuv420p'
            if abs(s1 - s0) < 0.005 and abs(x1 - x0) < 2 and abs(y1 - y0) < 2:
                vf = (f'setpts=PTS/{sp},' if sp != 1 else '') + \
                     f'scale=w=trunc(iw*{s0}/2)*2:h=-2,pad=w=iw+{W * 2}:h=ih+{H * 2}:x={W}:y={H}:color=black,' \
                     f'crop={W}:{H}:{W - x0}:{H - y0},setsar=1,fps={FPS},format=yuv420p'
            af = (f'atempo={sp},' if sp >= 0.5 else f'atempo=0.5,atempo={sp / 0.5:.3f},') if sp != 1 else ''  # 0.5 미만은 두 번 걸기
            s_len = dur * sp
            run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(s_in), '-t', str(s_len + 0.1), '-i', src,
                 '-f', 'lavfi', '-t', str(dur), '-i', 'anullsrc=r=44100:cl=stereo',
                 '-filter_complex', f'[0:v]{vf}[v];[0:a]{af}aresample=44100,aformat=channel_layouts=stereo[a0];'
                 f'[a0][1:a]amix=inputs=2:duration=longest:normalize=0[a]',
                 '-map', '[v]', '-map', '[a]', '-t', f'{dur:.3f}', '-c:v', 'libx264', '-crf', '18',
                 '-c:a', 'pcm_s16le', p.replace('.mp4', '.mov')])
        else:
            run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(c['ref_in']), '-t', str(dur), '-i', ref,
                 '-f', 'lavfi', '-t', str(dur), '-i', 'anullsrc=r=44100:cl=stereo',
                 '-filter_complex', f'[0:v]hue=s=0,scale={W}:{H},setsar=1,fps={FPS},format=yuv420p[v]',
                 '-map', '[v]', '-map', '1:a', '-t', f'{dur:.3f}', '-c:v', 'libx264', '-crf', '18',
                 '-c:a', 'pcm_s16le', p.replace('.mp4', '.mov')])
        parts.append(p.replace('.mp4', '.mov'))
    if changed:
        json.dump(d, open(a.json, 'w'), ensure_ascii=False, indent=1)
    lst = os.path.join(tmp, 'list.txt')
    open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    base = os.path.join(tmp, 'base.mov')
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', base])
    total = clips[-1]['ref_out']

    # 겹쳐 얹을 그림들
    ov = []  # (png, t0, t1)
    if d.get('header'):
        old = [k for k in ('bait_box', 'line1', 'line2') if k in d['header']]
        if old and not any(k in d['header'] for k in ('box', 'title', 'band')):
            print(f'경고: header 옛 형식 키 {old}는 읽지 않는다. box/title[]/band 형식으로 바꿔야 제목 띠가 나온다')
        header_png(d['header'], os.path.join(tmp, 'hd.png'))
        ov.append((os.path.join(tmp, 'hd.png'), 0, total))
    ls = d.get('list') or {}
    ranked = sorted([c for c in clips if isinstance(c.get('rank'), int)], key=lambda c: c['ref_in'])
    if ls.get('y_first_center') and ranked:
        n = max(c['rank'] for c in ranked)
        filled = set()
        for j, c in enumerate(ranked):
            filled = filled | {c['rank']}
            pth = os.path.join(tmp, f'ls{j}.png')
            list_png(ls, n, filled, pth, cur=c['rank'])
            t1 = ranked[j + 1]['ref_in'] if j + 1 < len(ranked) else total
            ov.append((pth, c['ref_in'], t1))
    for j, t in enumerate(d.get('texts', [])):
        if 'style' in t:
            continue
        pth = os.path.join(tmp, f'tx{j:02d}.png')
        text_png(t, pth)
        if 'anim' in t and '깜빡' in str(t['anim']):
            m = re.search(r'(\d+)\s*회', str(t['anim']))
            k = int(m.group(1)) if m else 3
            step = (t['t1'] - t['t0']) / (2 * k - 1)
            for q in range(k):
                ov.append((pth, t['t0'] + 2 * q * step, t['t0'] + (2 * q + 1) * step))
        else:
            ov.append((pth, t['t0'], t['t1']))

    # 글자 층: 매 프레임 그려서 파이프로 넘긴다(움직이는·떨리는·깜빡이는 자막까지 참고 경로 그대로)
    from text_styles import render as render_text, render_p
    static = [(Image.open(pth), t0, t1) for pth, t0, t1 in ov if not os.path.basename(pth).startswith('tx')]
    sprites = []
    for t in d.get('texts', []):
        if 'style' not in t:
            continue
        ft = t.get('fit')
        if ft:  # fit_texts.py가 참고 프레임과 맞대어 고른 굵기·크기·테두리·위치
            sp = render_p(t['text'], t['style'], ft['size'], ft['sw'], ft['font'], t.get('color'),
                          tuple(ft['box']) if ft.get('box') else None, tuple(ft.get('pad') or (0, 0)), ft.get('ls', 0))
            dx, dy = ft['dx'], ft['dy']
        else:
            sp = render_text(t['text'], t['style'], int(t['w']), int(t['h']), t.get('color'))
            dx = dy = 0
        path = {int(round(q[0] * FPS)): (q[1], q[2]) for q in t.get('path', [])}
        hid = {int(round(q * FPS)) for q in t.get('hidden', [])}
        path = {k: (v[0] + dx, v[1] + dy) for k, v in path.items()}
        if t.get('fade_in') or t.get('fade_out') or t.get('alpha0') is not None:  # 새 키: 나타날 때 투명→불투명(초)
            sp = sp.copy()
        sprites.append((sp, int(round(t['t0'] * FPS)), int(round(t['t1'] * FPS)), (t['x'] + dx, t['y'] + dy), path, hid, t))
    old = [(pth, t0, t1) for pth, t0, t1 in ov if os.path.basename(pth).startswith('tx') and
           'style' not in d['texts'][int(os.path.basename(pth)[2:4])]]
    nfr = int(round(total * FPS))
    inputs = ['-i', base, '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{W}x{H}', '-r', str(FPS), '-i', 'pipe:0']
    fc = ['[0:v][1:v]overlay=0:0:format=auto[vt]']
    last = '[vt]'
    for j, (pth, t0, t1) in enumerate(old):
        inputs += ['-i', pth]
        fc.append(f"{last}[{j + 2}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1:.3f})'[o{j}]")
        last = f'[o{j}]'
    ov = [None] * (len(old) + 1)  # 아래 오디오 입력 번호 계산용
    # 소리: 원본(음량 조절) + 효과음 + 배경음악
    na = len(ov) + 1
    sg = float(d.get('source_gain_db', -3))
    amix = [f'[0:a]volume={sg}dB[src]']
    alabels = ['[src]']
    sfxdir = os.path.join(root, 'episodes/assets/sfx')
    for j, s in enumerate(d.get('sfx', [])):
        f = (s.get('match') or {}).get('file')
        if not f:
            continue
        fp = f if os.path.isabs(f) else os.path.join(sfxdir, os.path.basename(f))
        if not os.path.exists(fp):
            continue
        inputs += ['-i', fp]
        ms = int(float(s['t']) * 1000)
        g = float(s.get('gain_db', -4))
        fr = float((s.get('match') or {}).get('from', 0))
        cut = f",atrim={fr}:{fr + float(s['dur'])},asetpts=PTS-STARTPTS" if s.get('dur') else (f',atrim={fr},asetpts=PTS-STARTPTS' if fr else '')
        amix.append(f'[{na}:a]aresample=44100,aformat=channel_layouts=stereo{cut},volume={g}dB,adelay={ms}|{ms}[s{j}]')
        alabels.append(f'[s{j}]')
        na += 1
    bg = d.get('bgm') or {}
    # 새 키 bgm.segments[]: 구간마다 {start,end,offset,gain_db}(file은 bgm.file 공용). 없으면 예전 단일 구간
    for k, bgs in enumerate(([dict(bg, **sg_) for sg_ in bg['segments']] if bg.get('segments') else [bg])):
        if bgs.get('file') and os.path.exists(os.path.join(root, bgs['file'])):
            inputs += ['-i', os.path.join(root, bgs['file'])]
            st, en = float(bgs.get('start', 0)), float(bgs.get('end', total))
            ms = int(st * 1000)
            amix.append(f"[{na}:a]aresample=44100,aformat=channel_layouts=stereo,atrim={bgs.get('offset', 0)}:"
                        f"{float(bgs.get('offset', 0)) + en - st},asetpts=PTS-STARTPTS,volume={bgs.get('gain_db', -18)}dB,"
                        f'adelay={ms}|{ms}[bgm{k}]')
            alabels.append(f'[bgm{k}]')
            na += 1
    amix.append(f"{''.join(alabels)}amix=inputs={len(alabels)}:duration=first:normalize=0,alimiter=limit=0.95[aout]")
    script = os.path.join(tmp, 'fc.txt')
    open(script, 'w').write(';\n'.join(fc + amix))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    pr = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-/filter_complex', script,
                           '-map', last, '-map', '[aout]', '-t', f'{total:.3f}', '-c:v', 'libx264', '-crf', '20',
                           '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', out],
                          stdin=subprocess.PIPE)
    for i in range(nfr):
        tt = i / FPS
        fr = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        for im, t0, t1 in static:
            if t0 <= tt < t1:
                fr.alpha_composite(im)
        for sp, f0, f1, xy, path, hid, tt_ in sprites:
            if f0 <= i < f1 and i not in hid:
                if tt_.get('fade_in') or tt_.get('fade_out'):
                    al = 1.0
                    if tt_.get('fade_in'):
                        a0 = float(tt_.get('alpha0', 0.3))
                        al = min(al, a0 + (1 - a0) * (i - f0) / max(1, tt_['fade_in'] * FPS))
                    if tt_.get('fade_out'):
                        al = min(al, (f1 - i) / max(1, tt_['fade_out'] * FPS))
                    sp = sp.copy()
                    sp.putalpha(sp.getchannel('A').point(lambda v, al=al: int(v * al)))
                if path:
                    k = min(path, key=lambda q: abs(q - i))
                    xy = path[k]
                fr.alpha_composite(sp.crop((max(0, -int(xy[0])), max(0, -int(xy[1])), sp.width, sp.height)),
                                   (max(0, int(xy[0])), max(0, int(xy[1]))))
        pr.stdin.write(fr.tobytes())
    pr.stdin.close()
    if pr.wait():
        raise SystemExit('ffmpeg 실패')
    print(out, f'자막 {len(sprites)}개, 효과음 {len(alabels) - 1}개')


if __name__ == '__main__':
    main()
