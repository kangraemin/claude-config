#!/usr/bin/env python3
"""가무리형 3번(따라 만든 것): 원본 클립에 가무리 편집(위 검정 띠 제목 2줄, 대사+이름표, ** 해설 박스, 효과음, 배경음악)을 얹는다.
build_copy.py의 clip 배치 로직(measure_place 등)을 가져다 쓴다. build_copy.py는 건드리지 않는다.
사용: python3 copy_gamuri.py docs/ref-gamuri/sources/<ID>.json [--out media/out/copy_<ID>.mp4]
JSON(+ 같은 폴더 <ID>.texts.json 이 있으면 그 키로 덮어 읽음):
- clips[], video_area{y0,y1}, source_gain_db, sfx[], bgm  → build_copy.py와 같다
- header{band{y0,y1,fill}, title[{text,x,y,w,h,color}]}  x,y,w,h = 글자 색 픽셀 범위(참고 프레임 실측)
- subs[]  {t0,t1,text,color,bbox[x0,y0,x1,y1],label,label_bbox, anim?}  대사: 노랑/분홍 글자+검정 테두리·그림자, 위에 검정 박스+청록 이름표
- narr[]  {t0,t1,text,color,bbox,rot}  해설: 검정 박스(회전)+글자 ("**…**")
- 자막은 참고처럼 한 프레임에 나타나고 한 프레임에 사라진다(움직임·크기 변화 없음, 06ul9H_qykw 실측)
"""
import argparse, json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(__file__))
import build_copy as bc
from build_copy import W, H, FPS, run, hexc

CAND = os.path.expanduser('~/programming/vibecoding/쇼츠/assets/fonts_cand/')
FONT = CAND + 'GmarketSansTTFBold.ttf'
CYAN = (24, 248, 240)
LABEL_PAD = 15      # 이름표 검정 박스 = 글자 범위 + 15px(참고 06ul9H_qykw 실측)
SUB_W, SUB_DY, LABEL_W = 1.025, 3, 1.03
NARR_PAD = (17, 24)
NARR_W, NARR_DY = 1.012, 3  # 해설 박스 여백 (가로, 세로)


def fit_font(text, w, h=None, stroke=0):
    d = ImageDraw.Draw(Image.new('L', (8, 8)))
    size = 100
    f = ImageFont.truetype(FONT, size)
    b = d.textbbox((0, 0), text, font=f)
    size = max(10, int(size * w / max(1, b[2] - b[0])))
    f = ImageFont.truetype(FONT, size)
    return f, d.textbbox((0, 0), text, font=f)


def sub_png(e, path):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = e['bbox']
    col = hexc(e.get('color'), '#ecfa04')
    f, b = fit_font(e['text'], (x1 - x0 + 1) * SUB_W)   # 실측: 같은 폭으로 맞추면 우리 글자가 2~4% 좁게 나와 보정
    tx = (x0 + x1) // 2 - (b[0] + b[2]) // 2
    ty = (y0 + y1) // 2 - (b[1] + b[3]) // 2 - SUB_DY
    sw = max(3, round(f.size * 0.09))
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((tx + 3, ty + 5), e['text'], font=f, fill=(0, 0, 0, 200), stroke_width=sw, stroke_fill=(0, 0, 0, 200))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(1.5)))
    d = ImageDraw.Draw(img)
    d.text((tx, ty), e['text'], font=f, fill=col, stroke_width=sw, stroke_fill=(0, 0, 0, 255))
    lb = e.get('label_bbox')
    if lb and e.get('label'):
        P = LABEL_PAD
        lf, lbb = fit_font(e['label'], (lb[2] - lb[0] + 1) * LABEL_W)
        d.rectangle([lb[0] - P, lb[1] - P, lb[2] + P, lb[3] + P], fill=(0, 0, 0, 255))
        d.text(((lb[0] + lb[2]) // 2 - (lbb[0] + lbb[2]) // 2, (lb[1] + lb[3]) // 2 - (lbb[1] + lbb[3]) // 2), e['label'], font=lf, fill=CYAN + (255,))
    img.save(path)


def narr_png(e, path, n=None):
    """해설 박스. n이 있으면 글자 앞 n개만 쓴 타자 연출 한 프레임(박스는 글자만큼만, 왼쪽 끝은 완성 박스와 같은 자리)."""
    x0, y0, x1, y1 = e['bbox']
    rot = float(e.get('rot', 4.5))
    col = hexc(e.get('color'), '#ecfa04')
    s = e['text']
    f, b = fit_font(s, (x1 - x0 + 1) * NARR_W)
    tw, th = b[2] - b[0], b[3] - b[1]
    px, py = NARR_PAD
    canvas = Image.new('RGBA', (tw + 2 * px, th + 2 * py), (0, 0, 0, 0))
    part = s if n is None else s[:max(1, n)]
    d0 = ImageDraw.Draw(Image.new('L', (8, 8)))
    pw = tw if n is None else max(8, d0.textbbox((0, 0), part, font=f)[2] - b[0])
    box = Image.new('RGBA', (pw + 2 * px, th + 2 * py), (0, 0, 0, 255))
    ImageDraw.Draw(box).text((px - b[0], py - b[1]), part, font=f, fill=col)
    canvas.paste(box, (0, 0))
    canvas = canvas.rotate(rot, expand=True, resample=Image.BICUBIC)
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 - NARR_DY
    img.alpha_composite(canvas, (cx - canvas.width // 2, cy - canvas.height // 2))
    img.save(path)


def spot_png(sl, path, area):
    """어둡게 + 원형 스포트라이트 오버레이. sl={cx,cy,r,dark(0~1 바깥 어둡기),feather(px)}"""
    import numpy as np
    cx, cy, r = float(sl.get('cx', W / 2)), float(sl.get('cy', (area[0] + H) / 2)), float(sl.get('r', 470))
    dark, fe = float(sl.get('dark', 0.85)), float(sl.get('feather', 40))
    yy, xx = np.mgrid[0:H, 0:W]
    dist = np.sqrt(((xx - cx) / float(sl.get('rx', 1))) ** 2 + (yy - cy) ** 2)
    t = np.clip((dist - (r - fe / 2)) / fe, 0, 1)
    t = t * t * (3 - 2 * t)
    a = (t * dark * 255).astype(np.uint8)
    a[:area[0]] = 0
    img = np.zeros((H, W, 4), np.uint8); img[:, :, 3] = a
    Image.fromarray(img, 'RGBA').save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json'); ap.add_argument('--out')
    a = ap.parse_args()
    jp = os.path.abspath(a.json)
    root = os.path.abspath(os.path.join(os.path.dirname(jp), '..', '..', '..'))
    d = json.load(open(jp))
    d_main = dict(d)
    tj = jp.replace('.json', '.texts.json')
    if os.path.exists(tj):
        d.update(json.load(open(tj)))
    vid = d['id']
    refdir = d.get('ref_dir') or 'media/ref-gamuri'
    ref = next(os.path.join(root, refdir, vid + e) for e in ('_hd.mp4', '.mp4') if os.path.exists(os.path.join(root, refdir, vid + e)))
    out = a.out or os.path.join(root, 'media/out', f'copy_{vid}.mp4')
    tmp = tempfile.mkdtemp(prefix='cg_')
    va = d.get('video_area', {})
    area = (va.get('y0', 540), va.get('y1', H))
    clips = sorted(d['clips'], key=lambda c: c['ref_in'])
    changed = False
    for c in clips:
        src = c.get('src_file')
        src = src if not src or os.path.isabs(src) else os.path.join(root, src)
        if c.get('found') and src and os.path.exists(src) and not c.get('place'):
            sp = float(c.get('speed') or 1)
            dur = c['ref_out'] - c['ref_in']
            a0 = bc.measure_place(ref, src, c['ref_in'] + 0.25, float(c['src_in']) + 0.25 * sp, area)
            a1 = bc.measure_place(ref, src, c['ref_out'] - 0.25, float(c['src_in']) + (dur - 0.25) * sp, area)
            c['place'] = {'s0': round(a0[1], 3), 'x0': a0[2], 'y0': a0[3], 's1': round(a1[1], 3), 'x1': a1[2], 'y1': a1[3],
                          'score': [round(a0[0], 2), round(a1[0], 2)]}
            changed = True
    parts = []
    for i, c in enumerate(clips):
        p = os.path.join(tmp, f'{i:02d}.mov')
        dur = c['ref_out'] - c['ref_in']
        src = c.get('src_file')
        if src and not os.path.isabs(src):
            src = os.path.join(root, src)
        if c.get('found') and src and os.path.exists(src) and c.get('freeze'):
            pl = c['place']
            fz = os.path.join(tmp, f'fz{i}.png')
            vf = f"scale=w=trunc(iw*{pl['s0']}/2)*2:h=-2,pad=w=iw+{W * 2}:h=ih+{H * 2}:x={W}:y={H}:color=black," \
                 f"crop={W}:{H}:{W - pl['x0']}:{H - pl['y0']},setsar=1"
            run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(c['src_in']), '-i', src, '-frames:v', '1', '-vf', vf, fz])
            run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-loop', '1', '-framerate', str(FPS), '-t', f'{dur:.3f}', '-i', fz,
                 '-f', 'lavfi', '-t', str(dur), '-i', 'anullsrc=r=44100:cl=stereo', '-map', '0:v', '-map', '1:a',
                 '-vf', f'fps={FPS},format=yuv420p', '-t', f'{dur:.3f}', '-c:v', 'libx264', '-crf', '18', '-c:a', 'pcm_s16le', p])
        elif c.get('found') and src and os.path.exists(src):
            sp = float(c.get('speed') or 1)
            pl = c['place']
            s0, s1, x0, x1, y0, y1 = pl['s0'], pl['s1'], pl['x0'], pl['x1'], pl['y0'], pl['y1']
            k = f'(t/{dur:.3f})'
            pre = f'setpts=PTS/{sp},' if sp != 1 else ''
            pre += 'hflip,' if c.get('flip') else ''
            if abs(s1 - s0) < 0.005 and abs(x1 - x0) < 2 and abs(y1 - y0) < 2:
                vf = pre + f'scale=w=trunc(iw*{s0}/2)*2:h=-2,pad=w=iw+{W * 2}:h=ih+{H * 2}:x={W}:y={H}:color=black,' \
                           f'crop={W}:{H}:{W - x0}:{H - y0},setsar=1,fps={FPS},format=yuv420p'
            else:
                vf = pre + f"scale=w='trunc(iw*({s0}+({s1}-{s0})*{k})/2)*2':h=-2:eval=frame," \
                           f"pad=w=iw+{W * 2}:h=ih+{H * 2}:x={W}:y={H}:color=black," \
                           f"crop={W}:{H}:x='{W}-({x0}+({x1}-{x0})*{k})':y='{H}-({y0}+({y1}-{y0})*{k})'," \
                           f'setsar=1,fps={FPS},format=yuv420p'
            af = (f'atempo={sp},' if sp >= 0.5 else f'atempo=0.5,atempo={sp / 0.5:.3f},') if sp != 1 else ''
            run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(c['src_in']), '-t', str(dur * sp + 0.1), '-i', src,
                 '-f', 'lavfi', '-t', str(dur), '-i', 'anullsrc=r=44100:cl=stereo',
                 '-filter_complex', f'[0:v]{vf}[v];[0:a]{af}aresample=44100,aformat=channel_layouts=stereo[a0];'
                 f'[a0][1:a]amix=inputs=2:duration=longest:normalize=0[a]',
                 '-map', '[v]', '-map', '[a]', '-t', f'{dur:.3f}', '-c:v', 'libx264', '-crf', '18', '-c:a', 'pcm_s16le', p])
        else:
            run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(c['ref_in']), '-t', str(dur), '-i', ref,
                 '-f', 'lavfi', '-t', str(dur), '-i', 'anullsrc=r=44100:cl=stereo',
                 '-filter_complex', f'[0:v]hue=s=0,scale={W}:{H},setsar=1,fps={FPS},format=yuv420p[v]',
                 '-map', '[v]', '-map', '1:a', '-t', f'{dur:.3f}', '-c:v', 'libx264', '-crf', '18', '-c:a', 'pcm_s16le', p])
        parts.append(p)
    if changed:
        json.dump(d_main, open(jp, 'w'), ensure_ascii=False, indent=1)
    lst = os.path.join(tmp, 'list.txt')
    open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    base = os.path.join(tmp, 'base.mov')
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c:v', 'libx264', '-crf', '14', '-r', str(FPS), '-pix_fmt', 'yuv420p', '-c:a', 'pcm_s16le', base])
    total = clips[-1]['ref_out']
    ov = []
    if d.get('header'):
        bc.header_png(d['header'], os.path.join(tmp, 'hd.png'))
        ov.append((os.path.join(tmp, 'hd.png'), 0, total))
    for i, c in enumerate(clips):
        sl = c.get('spotlight')
        if sl and not os.environ.get('COPY_NO_SPOT'):
            sl = sl if isinstance(sl, dict) else {}
            sp_png = os.path.join(tmp, f'spot{i}.png')
            spot_png(sl, sp_png, area)
            ov.append((sp_png, c['ref_in'], c['ref_out']))
    for k, sf in enumerate(d.get('spot_fx', [])):   # 컷 중간에 얹는 스포트라이트(정지화면 아님)
        if os.environ.get('COPY_NO_SPOT'):
            break
        sp_png = os.path.join(tmp, f'spotfx{k}.png')
        spot_png(sf, sp_png, area)
        ov.append((sp_png, sf['t0'], sf['t1']))
    moving = []   # 움직이는 자막: 프레임마다 위치를 바꿔 그려 파이프로 넘긴다
    for kind, fn in (('s', sub_png), ('n', narr_png)):
        for j, e in enumerate(d.get('subs' if kind == 's' else 'narr', [])):
            if not e.get('text'):
                continue
            pth = os.path.join(tmp, f'{kind}{j:02d}.png')
            fn(e, pth)
            if kind == 'n' and e.get('typed'):   # 타자 연출: 프레임마다 글자가 늘어난다(참고 실측 1~2글자/프레임)
                nf, L = int(e['typed']), len(e['text'])
                for k in range(nf):
                    tp = os.path.join(tmp, f'{kind}{j:02d}_t{k}.png')
                    narr_png(e, tp, n=-(-L * (k + 1) // (nf + 1)))
                    ov.append((tp, e['t0'] + k / FPS, e['t0'] + (k + 1) / FPS))
                ov.append((pth, e['t0'] + nf / FPS, e['t1']))
                continue
            if e.get('path'):
                im = Image.open(pth)
                bb = im.getbbox()
                moving.append((im.crop(bb), bb, e))
            else:
                ov.append((pth, e['t0'], e['t1']))
    inputs = ['-i', base]
    fc, last = [], '[0:v]'
    for j, (pth, t0, t1) in enumerate(ov):
        inputs += ['-i', pth]
        fc.append(f"{last}[{j + 1}:v]overlay=0:0:enable='gte(t,{t0 - 0.001:.3f})*lt(t,{t1 - 0.001:.3f})'[o{j}]")
        last = f'[o{j}]'
    na = len(ov) + 1
    if moving:
        inputs += ['-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{W}x{H}', '-r', str(FPS), '-i', 'pipe:0']
        fc.append(f'{last}[{na}:v]overlay=0:0:format=auto:shortest=0[om]')
        last = '[om]'
        na += 1
    sg = float(d.get('source_gain_db', 0))
    amix = [f'[0:a]volume={sg}dB[src]']
    if d.get('audio_map'):   # 소리 컷이 화면 컷과 다른 참고(doL5): 소리만 따로 이어 붙인다
        asrc = next(c['src_file'] for c in clips if c.get('found') and c.get('src_file'))
        asrc = asrc if os.path.isabs(asrc) else os.path.join(root, asrc)
        amix = ['[0:a]volume=-120dB[src0]']
        parts_a = []
        for k, m in enumerate(d['audio_map']):
            r0, r1 = m['ref']
            wav = os.path.join(tmp, f'am{k}.wav')   # 영상 스트림이 든 파일을 여러 번 열면 ffmpeg가 멈춰서 소리만 미리 뽑는다
            run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f"{r0 + m['audio_src_offset']:.3f}", '-t', f'{r1 - r0:.3f}', '-i', asrc,
                 '-vn', '-ar', '44100', '-ac', '2', '-af', f'volume={sg}dB,afade=t=in:d=0.01,afade=t=out:st={max(0, r1 - r0 - 0.01):.3f}:d=0.01', wav])
            inputs += ['-i', wav]
            ms = int(r0 * 1000)
            amix.append(f'[{na}:a]adelay={ms}|{ms}[am{k}]')
            parts_a.append(f'[am{k}]'); na += 1
        amix.append(f"[src0]{''.join(parts_a)}amix=inputs={len(parts_a) + 1}:duration=first:normalize=0[src]")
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
                    f'afade=t=out:st={max(0, en - st - 1.0):.2f}:d=1.0,adelay={ms}|{ms}[bgm]')
        alabels.append('[bgm]')
        na += 1
    amix.append(f"{''.join(alabels)}amix=inputs={len(alabels)}:duration=first:normalize=0,alimiter=limit=0.95[aout]")
    script = os.path.join(tmp, 'fc.txt')
    open(script, 'w').write(';\n'.join(fc + amix))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-/filter_complex', script, '-map', last, '-map', '[aout]',
           '-t', f'{total:.3f}', '-c:v', 'libx264', '-crf', '19', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', out]
    if moving:   # 움직이는 자막은 먼저 투명 영상 파일로 만든다(파이프로 바로 넣으면 ffmpeg가 멈춘다)
        mv = os.path.join(tmp, 'moving.mov')
        pr = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{W}x{H}',
                               '-r', str(FPS), '-i', 'pipe:0', '-c:v', 'qtrle', '-pix_fmt', 'argb', mv], stdin=subprocess.PIPE)
        blank = Image.new('RGBA', (W, H), (0, 0, 0, 0)).tobytes()
        for i in range(int(round(total * FPS))):
            fr = None
            for spr, bb, e in moving:
                if e['t0'] * FPS - 0.5 <= i < e['t1'] * FPS - 0.5:
                    path = {q[0]: q for q in e['path']}
                    k = min(path, key=lambda q: abs(q - i))
                    ox, oy = path[k][1] - e['path'][0][1], path[k][2] - e['path'][0][2]
                    if fr is None:
                        fr = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                    fr.alpha_composite(spr, (max(0, bb[0] + ox), max(0, bb[1] + oy)))
            pr.stdin.write(fr.tobytes() if fr else blank)
        pr.stdin.close()
        if pr.wait():
            raise SystemExit('ffmpeg 실패(움직이는 자막)')
        k0 = cmd.index('rawvideo') - 1
        del cmd[k0:k0 + 10]
        cmd[k0:k0] = ['-i', mv]
    run(cmd)
    print(out, f'대사 {sum(1 for e in d.get("subs", []) if e.get("text"))} 해설 {sum(1 for e in d.get("narr", []) if e.get("text"))} 효과음 {len(alabels) - 1 - (1 if bg.get("file") else 0)}')


if __name__ == '__main__':
    main()
