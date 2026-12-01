"""돼지감자 채널(연예인 TOP N 쇼츠) 형식으로 따라 만들기. build_copy.py의 함수를 가져다 쓰고, 이 채널 전용 자막·목록을 더한다.
사용: python3 copy_dwaejigamja.py docs/ref-dwaejigamja/sources/<ID>.json [--out media/out/copy_<ID>.mp4]
JSON 키(build_copy와 같은 것 + 이 채널):
- texts[]: kind line(흰 박스 검정 글씨 대사)|who(화자 괄호)|redbox|boom|note|title, t0,t1,text,x,y,w,h,fill,color,stroke,size_h
  anim: {in:"팝|슬라이드|페이드|없음", in_frames, scale0, overshoot, dy0, out:"...", out_frames, shake:px}
- header.title[]: text,x,y,w,h,color. header.band
- list.kind="lv": items[{text,x,y,w,h,t0,color,idle}] (t0부터 다음 항목 t0 전까지 color, 그 밖은 idle)
- chan: {font_line, font_title ...}
"""
import argparse, json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import build_copy as bc
from build_copy import W, H, FPS, run, hexc, font_for, measure_place

FONT_DIR = os.path.expanduser('~/Library/Fonts/')
FONTS = {'black': 'Pretendard-Black.otf', 'xbold': 'Pretendard-ExtraBold.otf', 'bold': 'Pretendard-Bold.otf',
         'semibold': 'Pretendard-SemiBold.otf'}


def fpath(name):
    return os.path.join(FONT_DIR, FONTS.get(name, FONTS['bold']))


def parse_stroke(s):
    if not s:
        return 0, '#000000'
    m = re.search(r'(\d+(?:\.\d+)?)\s*px', str(s))
    return (int(float(m.group(1))) if m else (7 if '굵' in str(s) else 4)), bc.hexc(s, '#000000')


def tag_img(t, chan):
    """자막 하나를 RGBA 작은 그림으로. 반환 (img, (cx, cy)) cx,cy는 화면에서 중심."""
    txt = t['text']
    kind = t.get('kind', 'line')
    w, h = int(t.get('w') or 0), int(t.get('h') or (96 if t.get('fill') else 80))
    fill = t.get('fill')
    color = hexc(t.get('color'), '#000000' if kind == 'line' else '#ffffff')
    font = fpath(t.get('font') or chan.get('font_' + kind) or ('bold' if kind in ('line', 'who') else 'black'))
    sw, sc = parse_stroke(t.get('stroke'))
    sz = float(t.get('size_h') or (h * 0.62 if fill else h * 0.8))
    if kind == 'line' and sz > 70:  # 일부 측정은 size_h에 박스 높이(96)를 적었다
        sz = 52
    ink = int(sz * float(chan.get('ink_scale', 1.17)))
    if kind == 'line' and fill:
        w = 0  # 박스 폭 = 글자폭 + 약 48(참고에서 잼)
    pad_x = int(t.get('pad_x', 14)) if fill else sw
    f = font_for(txt, ink, (w - 2 * pad_x) if w else None, font)
    d0 = ImageDraw.Draw(Image.new('L', (8, 8)))
    b = d0.textbbox((0, 0), txt, font=f, stroke_width=sw)
    tw, th = b[2] - b[0], b[3] - b[1]
    bw = (tw + 48 if (not w) and fill else w) or tw + 2 * pad_x
    bh = h if fill else th + 2 * sw
    m = 24
    img = Image.new('RGBA', (bw + 2 * m, bh + 2 * m), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if fill:
        d.rectangle([m, m, m + bw, m + bh], fill=hexc(fill))
    if t.get('glow'):
        g = Image.new('RGBA', img.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).text((m + (bw - tw) // 2 - b[0], m + (bh - th) // 2 - b[1]), txt, font=f, fill=hexc(t['glow']),
                               stroke_width=sw + 6, stroke_fill=hexc(t['glow']))
        img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(8)))
        d = ImageDraw.Draw(img)
    who = t.get('who')
    if who and fill:  # 화자 줄(위) + 대사 줄(아래) 한 박스
        wf = font_for(who['text'], ink, None, font)
        wb = d.textbbox((0, 0), who['text'], font=wf)
        d.text((m + (bw - (wb[2] - wb[0])) // 2 - wb[0], m + 14 - wb[1]), who['text'], font=wf,
               fill=hexc(who.get('color'), '#ffffff'))
        d.text((m + (bw - tw) // 2 - b[0], m + bh - 14 - th - b[1]), txt, font=f, fill=color, stroke_width=sw, stroke_fill=sc)
    else:
        d.text((m + (bw - tw) // 2 - b[0], m + (bh - th) // 2 - b[1]), txt, font=f, fill=color,
               stroke_width=sw, stroke_fill=sc)
    x = t.get('x')
    if x is None:
        x = (W - bw) // 2
    y = t.get('y') if t.get('y') is not None else 1251
    return img, (x + bw / 2, y + bh / 2)


def anim_state(t, i):
    """프레임 i에서 (scale, dx, dy, alpha)."""
    a = t.get('anim') or {}
    f0, f1 = int(round(t['t0'] * FPS)), int(round(t['t1'] * FPS))
    k = i - f0
    sc, dx, dy, al = 1.0, 0.0, 0.0, 1.0
    n = int(a.get('in_frames') or 0)
    kind = str(a.get('in') or '없음')
    if n and 0 <= k < n:
        u = (k + 1) / n
        if '팝' in kind:
            s0, ov = float(a.get('scale0', 0.6)), float(a.get('overshoot', 1.1))
            sc = s0 + (ov - s0) * (u / 0.6) if u < 0.6 else ov + (1 - ov) * ((u - 0.6) / 0.4)
        elif '슬라이드' in kind:
            dy = float(a.get('dy0', 30)) * (1 - u)
            al = u
        elif '페이드' in kind:
            al = u
    no = int(a.get('out_frames') or 0)
    ok = str(a.get('out') or '없음')
    if no and i >= f1 - no and ok != '없음':
        u = (f1 - i) / no
        if '팝' in ok:
            sc *= max(0.1, u)
        al *= max(0.0, min(1, u)) if ('페이드' in ok or '팝' in ok) else 1
    lp = str(a.get('loop') or '')
    if lp:
        m = re.search(r'(\d+)\s*px', lp)
        amp = float(m.group(1)) if m else 20
        if '폴짝' in lp or '위아래' in lp:
            dy -= amp * 0.5 * (1 if (k // 3) % 2 == 0 else 0) * (1 if '폴짝' in lp else 1)
        elif '흔' in lp:
            dx += 4 * (1 if (k // 3) % 2 else -1)
    sh = float(a.get('shake', 0))
    if sh:
        dx += sh * (1 if i % 2 else -1)
    return sc, dx, dy, al


def header_dj(hd, path, chan):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    band = hd.get('band', {})
    d.rectangle([0, band.get('y0', 0), W, band.get('y1', 360)], fill=hexc(band.get('fill'), '#000000'))
    font = fpath(chan.get('font_title', 'xbold'))
    if chan.get('font_title') == 'gmarket':
        from text_styles import FONTS as TF
        font = TF['gmarket']
    for ln in hd.get('title', []):
        sw = int(ln.get('sw', 0))
        size = 20
        while size < 220:
            f = ImageFont.truetype(font, size)
            b = d.textbbox((0, 0), ln['text'], font=f, stroke_width=sw)
            if b[3] - b[1] >= ln['h'] * 1.12 or b[2] - b[0] >= ln['w']:
                break
            size += 1
        d.text((ln['x'] - b[0], ln['y'] - b[1]), ln['text'], font=f, fill=hexc(ln.get('color'), '#ffffff'),
               stroke_width=sw, stroke_fill=hexc(ln.get('stroke'), '#000000'))
    img.save(path)


def rank_png(ls, n, filled, path_unused=None):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = fpath(ls.get('font', 'bold'))
    for r in range(1, n + 1):
        s = f'{r}.' + (ls['items'].get(f'r{r}', '') if r in filled else '')
        f = font_for('1.납득', int(ls.get('height', 60) * ls.get('ink', 0.62)), None, font)
        b = d.textbbox((0, 0), s, font=f, stroke_width=4)
        cy = ls['y_first_center'] + (r - 1) * ls['line_gap']
        col = hexc((ls.get('colors') or {}).get(f'r{r}'), '#ffffff')
        d.text((ls['x'] - b[0], cy - (b[1] + b[3]) // 2), s, font=f, fill=col, stroke_width=4, stroke_fill='#000000')
    return img


def num_png(ls, t):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = font_for('1.납득', int(ls.get('font_ink_h', 45)), None, fpath('bold'))
    for r in ls['rows']:
        s = r['num'] + (r['name'] if t >= r['t_fill'] else '')
        b = d.textbbox((0, 0), s, font=f, stroke_width=4)
        cy = ls['y_first_center'] + (r['row'] - 1) * ls['line_gap']
        d.text((ls['x'] - b[0], cy - (b[1] + b[3]) // 2), s, font=f, fill=hexc(r.get('color'), '#ffffff'),
               stroke_width=4, stroke_fill='#000000')
    return img


def lv_png(ls, t, chan):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = fpath(ls.get('font', 'black'))
    items = ls['items']
    for j, it in enumerate(items):
        nxt = items[j + 1]['t0'] if j + 1 < len(items) else 1e9
        on = it['t0'] <= t < nxt
        col = hexc(it.get('color') or ls.get('current_color'), '#22ff22') if on else hexc(it.get('idle'), '#ffffff')
        it = dict(it, y=it.get('y', ls.get('y')), h=it.get('h', ls.get('h')))
        f = font_for(it['text'], int(it['h']), int(it.get('w') or 0) or None, font)
        sw = int(ls.get('sw', 4))
        b = d.textbbox((0, 0), it['text'], font=f, stroke_width=sw)
        d.text((it['x'] - b[0], it['y'] - b[1]), it['text'], font=f, fill=col, stroke_width=sw,
               stroke_fill=hexc(ls.get('stroke'), '#000000'))
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('--out')
    a = ap.parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(a.json), '..', '..', '..'))
    d = json.load(open(a.json))
    chan = d.get('chan') or {}
    vid = d['id']
    refdir = os.path.join(root, d.get('ref_dir') or 'media/ref-dwaejigamja')
    ref = next(os.path.join(refdir, vid + e) for e in ('_hd.mp4', '.mp4') if os.path.exists(os.path.join(refdir, vid + e)))
    out = a.out or os.path.join(root, 'media/out', f'copy_{vid}.mp4')
    tmp = tempfile.mkdtemp(prefix='copydj_')
    va = d.get('video_area', {})
    area = (va.get('y0', 0), va.get('y1', H))
    clips = sorted(d['clips'], key=lambda c: c['ref_in'])
    changed = False
    for c in clips:
        src = c.get('src_file')
        src = src if not src or os.path.isabs(src) else os.path.join(root, src)
        if c.get('found') and src and os.path.exists(src) and not c.get('place'):
            sp = float(c.get('speed') or 1)
            dur = c['ref_out'] - c['ref_in']
            e = min(0.25, dur / 3)
            a0 = measure_place(ref, src, c['ref_in'] + e, float(c['src_in']) + e * sp, area)
            a1 = measure_place(ref, src, c['ref_out'] - e, float(c['src_in']) + (dur - e) * sp, area)
            c['place'] = {'s0': round(a0[1], 3), 'x0': a0[2], 'y0': a0[3], 's1': round(a1[1], 3), 'x1': a1[2],
                          'y1': a1[3], 'score': [round(a0[0], 2), round(a1[0], 2)]}
            changed = True
    for c in clips:  # 약하게 맞은 컷은 영상 칸을 꽉 채우는 배치(가운데 맞춤)
        pl = c.get('place')
        src = c.get('src_file')
        src = src if not src or os.path.isabs(src) else os.path.join(root, src)
        if pl and min(pl.get('score', [1])) < 0.5 and not pl.get('fixed') and src and os.path.exists(src):
            sw_, sh_ = [int(v) for v in run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries',
                                           'stream=width,height', '-of', 'csv=p=0', src]).strip().split(',')[:2]]
            sc_ = max(W / sw_, (area[1] - area[0]) / sh_)
            x_, y_ = int((W - sw_ * sc_) / 2), int(area[0] + ((area[1] - area[0]) - sh_ * sc_) / 2)
            pl.update(s0=round(sc_, 3), s1=round(sc_, 3), x0=x_, x1=x_, y0=y_, y1=y_, cover=True)
    parts = []
    for i, c in enumerate(clips):
        p = os.path.join(tmp, f'{i:03d}.mov')
        dur = c['ref_out'] - c['ref_in']
        src = c.get('src_file')
        if src and not os.path.isabs(src):
            src = os.path.join(root, src)
        if c.get('found') and src and os.path.exists(src):
            sp = float(c.get('speed') or 1)
            pl = c['place']
            s0, s1, x0, x1, y0, y1 = pl['s0'], pl['s1'], pl['x0'], pl['x1'], pl['y0'], pl['y1']
            k = f'(t/{max(dur, 0.04):.3f})'
            vf = (f'setpts=PTS/{sp},' if sp != 1 else '')
            if abs(s1 - s0) < 0.005 and abs(x1 - x0) < 2 and abs(y1 - y0) < 2:
                vf += (f'scale=w=trunc(iw*{s0}/2)*2:h=-2,pad=w=iw+{W * 2}:h=ih+{H * 2}:x={W}:y={H}:color=black,'
                       f'crop={W}:{H}:{W - x0}:{H - y0},setsar=1,fps={FPS},format=yuv420p')
            else:
                vf += (f"scale=w='trunc(iw*({s0}+({s1}-{s0})*{k})/2)*2':h=-2:eval=frame,"
                       f"pad=w=iw+{W * 2}:h=ih+{H * 2}:x={W}:y={H}:color=black,"
                       f"crop={W}:{H}:x='{W}-({x0}+({x1}-{x0})*{k})':y='{H}-({y0}+({y1}-{y0})*{k})',"
                       f'setsar=1,fps={FPS},format=yuv420p')
            af = f'atempo={sp},' if sp != 1 else ''
            run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(c['src_in']), '-t', str(dur * sp + 0.1), '-i', src,
                 '-f', 'lavfi', '-t', str(dur), '-i', 'anullsrc=r=44100:cl=stereo',
                 '-filter_complex', f'[0:v]{vf}[v];[0:a]{af}aresample=44100,aformat=channel_layouts=stereo[a0];'
                 f'[a0][1:a]amix=inputs=2:duration=longest:normalize=0[a]',
                 '-map', '[v]', '-map', '[a]', '-t', f'{dur:.3f}', '-c:v', 'libx264', '-crf', '18',
                 '-c:a', 'pcm_s16le', p])
        else:
            run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(c['ref_in']), '-t', str(dur), '-i', ref,
                 '-f', 'lavfi', '-t', str(dur), '-i', 'anullsrc=r=44100:cl=stereo',
                 '-filter_complex', f'[0:v]hue=s=0,scale={W}:{H},setsar=1,fps={FPS},format=yuv420p[v]',
                 '-map', '[v]', '-map', '1:a', '-t', f'{dur:.3f}', '-c:v', 'libx264', '-crf', '18',
                 '-c:a', 'pcm_s16le', p])
        parts.append(p)
    if changed:
        json.dump(d, open(a.json, 'w'), ensure_ascii=False, indent=1)
    lst = os.path.join(tmp, 'list.txt')
    open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    base = os.path.join(tmp, 'base.mov')
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', base])
    total = clips[-1]['ref_out']
    nfr = int(round(total * FPS))

    hdp = os.path.join(tmp, 'hd.png')
    header_dj(d.get('header') or {}, hdp, chan)
    hdimg = Image.open(hdp)
    ls = d.get('list') or {}
    tags = [(t,) + tag_img(t, chan) for t in d.get('texts', [])]
    inputs = ['-i', base, '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{W}x{H}', '-r', str(FPS), '-i', 'pipe:0']
    fc = ['[0:v][1:v]overlay=0:0:format=auto[vt]']
    na = 2
    sg = float(d.get('source_gain_db') or 0)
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
    if bg.get('file') and os.path.exists(os.path.join(root, bg['file'])):
        inputs += ['-i', os.path.join(root, bg['file'])]
        st, en = float(bg.get('start', 0)), float(bg.get('end', total))
        ms = int(st * 1000)
        amix.append(f"[{na}:a]aresample=44100,aformat=channel_layouts=stereo,atrim={bg.get('offset', 0)}:"
                    f"{float(bg.get('offset', 0)) + en - st},asetpts=PTS-STARTPTS,volume={bg.get('gain_db', -18)}dB,"
                    f'adelay={ms}|{ms}[bgm]')
        alabels.append('[bgm]')
        na += 1
    amix.append(f"{''.join(alabels)}amix=inputs={len(alabels)}:duration=first:normalize=0,alimiter=limit=0.95[aout]")
    script = os.path.join(tmp, 'fc.txt')
    open(script, 'w').write(';\n'.join(fc + amix))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    pr = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-/filter_complex', script,
                           '-map', '[vt]', '-map', '[aout]', '-t', f'{total:.3f}', '-c:v', 'libx264', '-crf', '20',
                           '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', out],
                          stdin=subprocess.PIPE)
    cache = {}
    for i in range(nfr):
        tt = i / FPS
        fr = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        fr.alpha_composite(hdimg)
        if ls.get('kind') == 'rank_plain':
            fl = frozenset(c['rank'] for c in clips if isinstance(c.get('rank'), int) and c['ref_in'] <= tt + 1e-6)
            if fl not in cache:
                cache[fl] = rank_png(ls, max(c['rank'] for c in clips if isinstance(c.get('rank'), int)), fl)
            fr.alpha_composite(cache[fl])
        if ls.get('kind') == 'num':
            key = ('n',) + tuple(tt >= r['t_fill'] for r in ls['rows'])
            if key not in cache:
                cache[key] = num_png(ls, tt)
            fr.alpha_composite(cache[key])
        if ls.get('kind') == 'lv':
            key = tuple(it['t0'] <= tt for it in ls['items'])
            if key not in cache:
                cache[key] = lv_png(ls, tt, chan)
            fr.alpha_composite(cache[key])
        for t, img, (cx, cy) in tags:
            f0, f1 = int(round(t['t0'] * FPS)), int(round(t['t1'] * FPS))
            if not (f0 <= i < f1):
                continue
            sc, dx, dy, al = anim_state(t, i)
            im = img
            if abs(sc - 1) > 0.01:
                im = img.resize((max(1, int(img.width * sc)), max(1, int(img.height * sc))), Image.BICUBIC)
            if al < 0.99:
                im = im.copy()
                im.putalpha(im.getchannel('A').point(lambda v: int(v * al)))
            px, py = int(cx + dx - im.width / 2), int(cy + dy - im.height / 2)
            fr.alpha_composite(im.crop((max(0, -px), max(0, -py), min(im.width, W - px), min(im.height, H - py))),
                               (max(0, px), max(0, py)))
        pr.stdin.write(fr.tobytes())
    pr.stdin.close()
    if pr.wait():
        raise SystemExit('ffmpeg 실패')
    print(out, f'자막 {len(tags)}개, 효과음 {len(alabels) - 1}개')


if __name__ == '__main__':
    main()
