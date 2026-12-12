"""[fr3en: copy_krabroad_fr3.py 복사본, 영어 해설 목소리·위 제목 가운데·영상 위치·자막 영상 아래 옵션 추가]
[fr3 새 편용 복사본] 외국인3(krabroad) k_antenna 형식 따라 만들기: 틱톡 한 편을 다시 편집해 한국어 목소리 해설 + 초록 자막을 얹는 영상.
build_copy.py가 못 하는 것(컷마다 확대·이동, 목소리 해설 TTS, 구간별 원본 소리 섞기, 모자이크·스피너·반짝이)을 여기서 직접 한다.

사용: python3 docs/ref-krabroad/copy_krabroad_kantenna.py docs/ref-krabroad/sources/EvLT0uS50PY.json [--out media/out/copy_EvLT0uS50PY.mp4]
JSON의 clips[].place(1080 기준 s,x,y), header, texts, narration, sfx를 읽는다.
"""
import sys, argparse, asyncio, json, math, os, subprocess, tempfile
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FD = os.path.expanduser('~/Library/Fonts/')
F_BLACK, F_XB, F_JUA = FD + 'Pretendard-Black.otf', FD + 'Pretendard-ExtraBold.otf', FD + 'Jua-Regular.ttf'
VOICE = 'en-US-JennyNeural'


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode:
        raise SystemExit(' '.join(map(str, cmd))[:200] + '\n' + r.stderr.decode(errors='replace')[-1200:])


def hexrgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def text_layer(text, font_path, size, fill, stroke_w, stroke_fill=(0, 0, 0), shear=0.0, glow=None):
    f = ImageFont.truetype(font_path, size)
    bb = ImageDraw.Draw(Image.new('L', (4, 4))).textbbox((0, 0), text, font=f, stroke_width=stroke_w)
    pad = 40
    w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if glow:
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((pad - bb[0], pad - bb[1]), text, font=f, fill=glow + (255,), stroke_width=stroke_w + 6, stroke_fill=glow + (255,))
        from PIL import ImageFilter
        g = g.filter(ImageFilter.GaussianBlur(10))
        im = Image.alpha_composite(im, g)
        d = ImageDraw.Draw(im)
    d.text((pad - bb[0], pad - bb[1]), text, font=f, fill=fill + (255,), stroke_width=stroke_w, stroke_fill=stroke_fill + (255,))
    if shear:
        im = im.transform(im.size, Image.AFFINE, (1, shear, -shear * h / 2, 0, 1, 0), Image.BICUBIC)
    return np.array(im), pad


def fit_size(text, font_path, target_w, stroke_w):
    lo, hi = 20, 200
    while lo < hi:
        m = (lo + hi + 1) // 2
        f = ImageFont.truetype(font_path, m)
        bb = ImageDraw.Draw(Image.new('L', (4, 4))).textbbox((0, 0), text, font=f, stroke_width=stroke_w)
        if bb[2] - bb[0] <= target_w:
            lo = m
        else:
            hi = m - 1
    return lo


def blend(canvas, layer, x, y):
    """RGBA(layer, RGB 순서) → BGR canvas."""
    h, w = layer.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    sub = layer[y0 - y:y1 - y, x0 - x:x1 - x]
    a = sub[..., 3:4].astype(np.float32) / 255
    rgb = sub[..., :3][..., ::-1].astype(np.float32)
    roi = canvas[y0:y1, x0:x1].astype(np.float32)
    canvas[y0:y1, x0:x1] = (roi * (1 - a) + rgb * a).astype(np.uint8)


def sparkle(canvas, cx, cy, r, alpha):
    ov = canvas.copy()
    pts = np.array([[cx, cy - r], [cx + r * .16, cy - r * .16], [cx + r, cy], [cx + r * .16, cy + r * .16],
                    [cx, cy + r], [cx - r * .16, cy + r * .16], [cx - r, cy], [cx - r * .16, cy - r * .16]], np.int32)
    cv2.fillPoly(ov, [pts], (255, 255, 255), cv2.LINE_AA)
    cv2.addWeighted(ov, alpha, canvas, 1 - alpha, 0, canvas)


def spinner(canvas, cx, cy, r, t):
    for i in range(12):
        ang = 2 * math.pi * i / 12
        a = ((i - t * 10) % 12) / 12
        col = int(255 * (0.3 + 0.7 * (1 - a)))
        p0 = (int(cx + r * 0.55 * math.cos(ang)), int(cy + r * 0.55 * math.sin(ang)))
        p1 = (int(cx + r * math.cos(ang)), int(cy + r * math.sin(ang)))
        cv2.line(canvas, p0, p1, (col, col, col), 14, cv2.LINE_AA)


_rng = np.random.RandomState(7)
SPARK = [(int(_rng.uniform(300, 1000)), int(_rng.uniform(520, 1100)), int(_rng.uniform(14, 48)), _rng.uniform(0, 6.28), _rng.uniform(6, 14)) for _ in range(16)]


def mosaic(canvas, box, blk=26):
    x0, y0, x1, y1 = box
    r = canvas[y0:y1, x0:x1]
    sm = cv2.resize(r, (max(1, (x1 - x0) // blk), max(1, (y1 - y0) // blk)), interpolation=cv2.INTER_AREA)
    canvas[y0:y1, x0:x1] = cv2.resize(sm, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)


async def _tts(text, path, rate, voice=None):
    import edge_tts
    await edge_tts.Communicate(text, voice or VOICE, rate=rate).save(path)


def dur(p):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p], capture_output=True, text=True).stdout)


def meandb(args):
    r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', *args, '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True)
    import re
    return float(re.search(r'mean_volume: (-?[\d.]+) dB', r.stderr).group(1))


def prep(d):
    """clips에 ref_in/ref_out을 채우고, 원본 시각(src) 기준 자막·해설을 완성본 시각(ref)으로 바꾼다."""
    t = 0.0
    for c in d['clips']:
        c['ref_in'] = round(t, 3)
        t += c['src_out'] - c['src_in']
        c['ref_out'] = round(t, 3)

    def to_ref(s):
        c = next(c for c in d['clips'] if c['src_in'] - 0.001 <= s <= c['src_out'] + 0.001)
        return c['ref_in'] + s - c['src_in']
    for x in d['subs'] + d['narration']:
        x['t0'], x['t1'] = round(to_ref(x['src0']), 3), round(to_ref(x['src1']), 3)
    return t


def mr_of(d):
    return d['_source_music_ratio']


def build_audio(d, tmp, total):
    """원본 소리(해설 구간은 끔) + 한국어 해설 + 배경음악(말소리보다 bgm_below_db 낮게)."""
    src = os.path.join(os.getcwd(), d['src_file'])
    mute = '+'.join(f"between(t,{n['t0']},{n['t1']})" for n in d['narration']) or '0'
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y']
    fc, labs = [], []
    n = 0
    for c in d['clips']:
        cmd += ['-ss', str(c['src_in']), '-t', str(c['src_out'] - c['src_in']), '-i', src]
        fc.append(f'[{n}:a]aresample=44100,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,volume={c.get("gain_db", 0)}dB[a{n}]')
        labs.append(f'[a{n}]')
        n += 1
    # 12/02 사용자 "졸리 김치영상은 배경음악이잇는데 왜 새로배경음악을까 ?": 원본 자체 음악이 절반 넘게 깔리면 우리 배경음악을 끄고,
    # 해설 구간도 원본을 0이 아니라 -15dB로만 줄여 음악이 끊기지 않게 한다(source_music.py로 클립별 음악 비율 측정).
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from source_music import music_ratio
    tl = sum(c['src_out'] - c['src_in'] for c in d['clips'])
    mr = sum(music_ratio(src, c['src_in'], c['src_out']) * (c['src_out'] - c['src_in']) for c in d['clips']) / tl
    d['_source_music_ratio'] = round(mr, 2)
    own_music = mr >= 0.5 and d.get('auto_bgm_off', True)
    print(f'원본 음악 비율 {mr:.0%}' + (' → 우리 배경음악 끔' if own_music else ''))
    duck = 0.18 if own_music else 0
    fc.append(f"{''.join(labs)}concat=n={n}:v=0:a=1,volume={d['source_gain_db']}dB,volume={duck}:enable='{mute}'[src]")
    mix = ['[src]']
    sys.path.insert(0, os.path.expanduser('~/programming/vibecoding/쇼츠/scripts'))
    import voice_make
    picked = voice_make.prepare(d['voice'], [x['text'] for x in d['narration']], d.get('narr_rate', '+6%')) if voice_make.is_custom(d.get('voice')) else None   # 12/12 사이트에서 고른 목소리, 못 뽑으면 멈춘다
    for j, nr in enumerate(d['narration']):
        mp = os.path.join(tmp, f'n{j}.mp3')
        if picked:
            mp = str(picked[j])
        else:
            asyncio.run(_tts(nr['text'], mp, d.get('narr_rate', '+6%'), d.get('voice')))
        tw = os.path.join(tmp, f'n{j}.wav')   # 앞뒤 무음을 잘라 실제 말 길이로 창에 맞춘다
        run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', mp, '-af', 'silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=1:stop_threshold=-45dB:stop_duration=0.15', tw])
        mp = tw
        win = nr['t1'] - nr['t0'] - 0.08
        tempo = max(1.0, dur(mp) / win)
        if tempo > 1.6:
            raise SystemExit(f'해설 {j} 너무 김: {dur(mp):.2f}s > 창 {win:.2f}s')
        cmd += ['-i', mp]
        ms = int(nr['t0'] * 1000)
        fc.append(f"[{n}:a]silenceremove=start_periods=1:start_threshold=-45dB,aresample=44100,aformat=channel_layouts=stereo,atempo={tempo:.3f},volume={d['narr_gain_db']}dB,adelay={ms}|{ms}[n{j}]")
        mix.append(f'[n{j}]')
        n += 1
    fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=longest:normalize=0,atrim=0:{total},apad=whole_dur={total}[sp]")
    sp = os.path.join(tmp, 'speech.wav')
    run(cmd + ['-filter_complex', ';'.join(fc), '-map', '[sp]', '-t', str(total), '-ar', '44100', sp])
    if own_music:
        d['_mix'] = None
        d['bgm']['_measured'] = dict(off='원본 음악 %d%%' % round(mr * 100))
        out = os.path.join(tmp, 'audio.wav')
        run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', sp, '-af', 'volume=-2dB,alimiter=limit=0.8:level=disabled', '-ar', '44100', out])
        return out
    # 배경음악: 말소리 평균 음량보다 below dB 낮게
    bg = os.path.join(os.getcwd(), d['bgm']['file'])
    from mix_check import fit
    gain, d['_mix'] = fit(sp, bg, total)
    d['bgm']['_measured'] = dict(d['_mix'])
    out = os.path.join(tmp, 'audio.wav')
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', sp, '-stream_loop', '-1', '-i', bg, '-filter_complex',
         f"[1:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{total},volume={gain}dB,afade=t=in:d=0.3,afade=t=out:st={total - 0.8}:d=0.8[b];"
         f"[0:a][b]amix=inputs=2:duration=first:normalize=0,volume=-2dB,alimiter=limit=0.8:level=disabled[a]", '-map', '[a]', '-t', str(total), '-ar', '44100', out])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('--out')
    a = ap.parse_args()
    __import__('sys').path.insert(0, '/Users/ram/.claude/skills/shorts-make/scripts'); __import__('speech_snap').ensure(a.json)  # 컷은 항상 문장 끝에서(12/05)
    d = json.load(open(a.json))
    out = a.out or f"media/out/{d['id']}.mp4"
    total = prep(d)
    nf = int(round(total * FPS))
    tmp = tempfile.mkdtemp(prefix='fr3_')

    # 고정 그림층(제목 띠, 출처 표기)
    h = d['header']
    band_h = h['band_h']
    l1, l2 = h['line1'], h['line2']
    s1 = fit_size(l1['text'], F_BLACK, l1['w'], 0)
    s2 = fit_size(l2['text'], F_BLACK, l2['w'], 0)
    L1, p1 = text_layer(l1['text'], F_BLACK, s1, (255, 255, 255), 0)
    L2, p2 = text_layer(l2['text'], F_BLACK, s2, hexrgb(l2['color']), 0)
    # 제목은 글자 칸 기준 가로 가운데(여백 40px 이하 검사)
    l1['x'] = (W - (L1.shape[1] - 2 * p1)) // 2
    l2['x'] = (W - (L2.shape[1] - 2 * p2)) // 2
    wm = d['watermark']
    sw = fit_size(wm['text'], F_XB, wm['w'], 0)
    LW, pw = text_layer(wm['text'], F_XB, sw, (255, 255, 255), 2)
    LW[..., 3] = (LW[..., 3] * wm['alpha']).astype(np.uint8)

    # 자막: 글자 크기는 가로 폭 기준(자막 모음에서 가장 긴 줄이 maxw에 들어가는 한 공통 크기)
    st = d['sub_style']
    longest = max(d['subs'] + d['narration'], key=lambda t: max(len(l) for l in t['text'].split('\n')))
    sz = min(st['size'], fit_size(max(longest['text'].split('\n'), key=len), F_BLACK, st['maxw'], st['stroke']))
    texts = []

    def stack(text, color, size, y0):
        """여러 줄('\n')이면 아래 줄이 st['y'] 자리에 오도록 위로 쌓는다."""
        lines = text.split('\n')
        out = []
        for i, ln in enumerate(lines):
            lay, pad = text_layer(ln, F_BLACK, size, color, st['stroke'])
            lh = lay.shape[0] - 2 * pad + 14
            out.append((lay, pad, lh))
        y = y0 - sum(o[2] for o in out[:-1])
        res = []
        for lay, pad, lh in out:
            res.append((lay, 540 - lay.shape[1] // 2, y - pad))
            y += lh
        return res
    for t in d['narration']:
        for lay, x, y in stack(t['text'], hexrgb(st['green']), sz, st['y']):
            texts.append((t['t0'], t['t1'], lay, x, y))
    for t in d['subs']:
        if t.get('style') == 'pink_glow':
            lay, pad = text_layer(t['text'], F_BLACK, int(sz * 1.45), (255, 255, 255), 0, glow=hexrgb(st['pink']))
            texts.append((t['t0'], t['t1'], lay, 540 - lay.shape[1] // 2, st['y'] - 20 - lay.shape[0] // 2 + 40))
        else:
            for lay, x, y in stack(t['text'], hexrgb(st['white']), sz, st['y']):
                texts.append((t['t0'], t['t1'], lay, x, y))

    audio = build_audio(d, tmp, total)
    cap = cv2.VideoCapture(d['src_file'])
    sfps = cap.get(cv2.CAP_PROP_FPS)
    va = d['video_area']          # 영상 위 y
    ch, cw = d['crop_h'], d['crop_w']
    vh = d.get('video_h', H - va)   # 영상 높이(없으면 맨 아래까지)
    cy0 = d.get('crop_y0', 0)
    vid_tmp = os.path.join(tmp, 'v.mp4')
    pr = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
                           '-i', '-', '-c:v', 'libx264', '-crf', '19', '-pix_fmt', 'yuv420p', vid_tmp], stdin=subprocess.PIPE)
    clips = d['clips']
    cur = None
    for fi in range(nf):
        t = fi / FPS + 1 / 60
        c = next((c for c in clips if c['ref_in'] <= t < c['ref_out']), clips[-1])
        st_ = c.get('v_in', c['src_in']) + (t - c['ref_in'])   # v_in: 소리는 src_in 그대로 두고 화면만 다른 원본 시각을 보여 줄 때
        want = int(round(st_ * sfps))
        if cur is None or want != cur[0]:
            if cur is None or want < cur[0] or want - cur[0] > 3:
                cap.set(cv2.CAP_PROP_POS_FRAMES, want)
            else:
                for _ in range(want - cur[0] - 1):
                    cap.grab()
            ok, fr = cap.read()
            if not ok:
                fr = cur[1]
            cur = (want, fr)
        fr = cur[1]
        fw = fr.shape[1]
        ccw = c.get('crop_w', cw)                       # 컷마다 확대(crop_w가 작을수록 크게). 높이는 영상 칸 비율로, 아래는 crop_bottom에 붙인다
        cch = int(round(ccw * vh / W)) if 'crop_w' in c else ch
        ccy = c.get('crop_y', (d.get('crop_bottom', cy0 + ch) - cch) if 'crop_w' in c else cy0)
        cx = int(min(max(c['cx'], ccw // 2), fw - ccw // 2))
        crop = fr[ccy:ccy + cch, cx - ccw // 2:cx - ccw // 2 + ccw]
        can = np.zeros((H, W, 3), np.uint8)
        can[va:va + vh] = cv2.resize(crop, (W, vh), interpolation=cv2.INTER_CUBIC)
        blend(can, L1, l1['x'] - p1, l1['y'] - p1)
        blend(can, L2, l2['x'] - p2, l2['y'] - p2)
        blend(can, LW, wm['x'] - pw, wm['y'] - pw)
        for t0, t1, lay, x, y in texts:
            if t0 <= t < t1:
                blend(can, lay, x, y)
        pr.stdin.write(can.tobytes())
    pr.stdin.close()
    pr.wait()
    os.makedirs(os.path.dirname(out), exist_ok=True)
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', vid_tmp, '-i', audio, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', out])
    qa_subs = [dict(a=t['t0'], b=t['t1'], y=d['sub_style']['y'], text=t['text'], style=t.get('style', 'white')) for t in d['subs']] + \
              [dict(a=t['t0'], b=t['t1'], y=d['sub_style']['y'], text=t['text'], style='green') for t in d['narration']]
    cuts = [c['ref_in'] for c in clips[1:]]
    # qa_short.py 호환 기록(H, subs a/b/y, narr, sfx 없음) + 이 스크립트의 측정값
    json.dump({'H': H, 'total': total, 'genre': 'fr', 'layout': 'band', 'subs': qa_subs, 'narr': [dict(t=t['t0'], d=t['t1'] - t['t0']) for t in d['narration']],
               'sfx': [], 'cuts': cuts, 'clips': clips, 'bgm': d['bgm'], 'sub_size': sz},
              open(out.replace('.mp4', '.cues.json'), 'w'), ensure_ascii=False, indent=1)
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    from mix_check import write
    write(out, total, mr_of(d), d['_mix'])
    print(out, total, d['bgm']['_measured'], 'sub_size', sz)


if __name__ == '__main__':
    main()
