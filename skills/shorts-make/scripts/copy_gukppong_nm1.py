"""국뽕(대핫민국형: 위 검정 띠 제목 2줄 + 영상 + 구절 자막) 새 편 렌더러. 제목+영상 덩어리를 세로 가운데에 둔다.
사용: python3 copy_gukppong_nm1.py episodes/nm1-tongyeong-seafood.json [--out media/out/x.mp4]
JSON: src, src_w, src_h, crop{x,y,h}(원본에서 자를 영역, 폭은 video_h 비율로 자동), cx(자를 가운데 x), video_y, video_h,
 title[2](흰, 주황), title_y(1줄 중심), segs[{a,b}](원본 초), subs[{a,b,text}](원본 초), sub_y, loudnorm
"""
import argparse, json, os, re, subprocess, tempfile, shutil
from PIL import Image, ImageDraw, ImageFont
W, H, FPS = 1080, 1920, 30
FD = os.path.expanduser('~/Library/Fonts/')
BLACK, WHITE, ORANGE = (0, 0, 0, 255), (255, 255, 255, 255), (255, 140, 0, 255)


import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mix_check import fit, own_music, write


def fit_font(name, text, size, maxw, sw=0):
    d = ImageDraw.Draw(Image.new('L', (8, 8)))
    while size > 30:
        f = ImageFont.truetype(FD + name, size)
        b = d.textbbox((0, 0), text, font=f, stroke_width=sw)
        if b[2] - b[0] <= maxw: return f, b
        size -= 2
    return f, b


def draw_center(im, text, cy, fill, size, maxw, sw=0, name='Pretendard-Black.otf'):
    f, b = fit_font(name, text, size, maxw, sw)
    d = ImageDraw.Draw(im)
    d.text(((W - (b[2] - b[0])) / 2 - b[0], cy - (b[3] - b[1]) / 2 - b[1]), text, font=f, fill=fill,
           stroke_width=sw, stroke_fill=(0, 0, 0, 255))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('json'); ap.add_argument('--out'); a = ap.parse_args()
    p = json.load(open(a.json)); out = a.out or f"media/out/{p['id']}.mp4"
    tmp = tempfile.mkdtemp(prefix='nm_')
    vy, vh = p['video_y'], p['video_h']
    # 제목 띠(영상 내내 고정)
    hd = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ImageDraw.Draw(hd).rectangle((0, 0, W, vy), fill=BLACK)
    ty = p['title_y']
    draw_center(hd, p['title'][0], ty, WHITE, 78, 980)
    draw_center(hd, p['title'][1], ty + 112, ORANGE, 78, 980)
    hp = os.path.join(tmp, 'hd.png'); hd.save(hp)
    # 출력 시각 매핑
    segs, acc, mp = p['segs'], 0.0, []
    for s in segs:
        mp.append((s['a'], s['b'], acc)); acc += s['b'] - s['a']
    total = acc
    def to_out(t):
        for a0, b0, o in mp:
            if a0 - 1e-6 <= t <= b0 + 1e-6: return o + t - a0
        raise SystemExit(f'자막 시각 {t}가 구간 밖')
    items = []
    for i, s in enumerate(p['subs']):
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        draw_center(im, s['text'], p.get('sub_y', 1440), WHITE, 76, 980, sw=7, name='Pretendard-ExtraBold.otf')
        f = os.path.join(tmp, f's{i}.png'); im.save(f)
        items.append((f, to_out(s['a']), to_out(s['b'])))
    nx = p['crop'].get('x_center'); ch = p['crop']['h']; cw = round(ch * W / vh)
    cx = max(0, min(p['src_w'] - cw, int(nx - cw / 2)))
    inputs = ['-i', p['src'], '-loop', '1', '-framerate', str(FPS), '-i', hp]
    fc, vl, al = [], [], []
    for i, s in enumerate(segs):
        fc.append(f"[0:v]trim={s['a']}:{s['b']},setpts=PTS-STARTPTS,fps={FPS},crop={cw}:{ch}:{cx}:{p['crop']['y']},scale={W}:{vh}:flags=lanczos[v{i}]")
        d = s['b'] - s['a']
        fc.append(f"[0:a]atrim={s['a']}:{s['b']},asetpts=PTS-STARTPTS,aresample=44100,aformat=channel_layouts=stereo,afade=t=in:d=0.02,afade=t=out:st={d - 0.02:.3f}:d=0.02[a{i}]")
        vl.append(f'[v{i}]'); al.append(f'[a{i}]')
    fc.append(''.join(x + y for x, y in zip(vl, al)) + f'concat=n={len(segs)}:v=1:a=1[cv][ca]')
    fc.append(f'color=black:s={W}x{H}:r={FPS}:d={total:.3f}[bg];[bg][cv]overlay=0:{vy}:shortest=1[l0];[l0][1:v]overlay=0:0:shortest=1[l1]')
    last = '[l1]'
    for j, (f, t0, t1) in enumerate(items):
        inputs += ['-i', f]
        fc.append(f"{last}[{j + 2}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1 - 0.034:.3f})'[o{j}]"); last = f'[o{j}]'
    af = p.get('loudnorm')
    ca = '[ca]'
    mix_rec, ratio = None, 0.0
    if True:
        # 12/03 사용자 "전복 먹는 일본아저씨 영상 비지엠왤케작음 ?": -15dB 고정+사이드체인이라 안 들렸다.
        # 11/07 지시(목소리보다 약 5dB만 작게)대로 말소리·음악 크기(LUFS)를 각각 재서 bgm_below(기본 5)dB 차이로 깐다. 말할 때 더 줄이지 않는다.
        bgf = p.get('bgm', 'episodes/assets/bgm-monkeys-spinning-monkeys.mp3')
        sp = os.path.join(tmp, 'sp.wav')
        sel = '+'.join(f"between(t,{s['a']},{s['b']})" for s in segs)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', p['src'], '-vn', '-af', f"aselect='{sel}',asetpts=N/SR/TB", sp], check=True)
        ratio = own_music(sp, total)
    if ratio >= 0.5:
        print(f'원본 음악 {ratio:.0%} → 우리 배경음악 끔'); mix_rec = None
    else:
        gain, mix_rec = fit(sp, bgf, total, p.get('bgm_below', 5))
        bi = inputs.count("-i")
        inputs += ['-stream_loop', '-1', '-i', bgf]
        fc.append(f"[{bi}:a]aresample=44100,aformat=channel_layouts=stereo,volume={gain:.2f}dB,"
                  f"atrim=0:{total:.3f},afade=t=in:d=0.3,afade=t=out:st={total - 1.2:.3f}:d=1.2[bgd];"
                  f"[ca][bgd]amix=inputs=2:normalize=0:duration=first[cam]")
        ca = '[cam]'
    fc.append(f"{ca}{'loudnorm=I=%s:TP=-1.5:LRA=9,' % af if af else ''}alimiter=limit=0.7:level=false:attack=1:release=50[fa]")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    scr = os.path.join(tmp, 'fc.txt'); open(scr, 'w').write(';\n'.join(fc))
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-/filter_complex', scr, '-map', last, '-map', '[fa]',
                        '-t', f'{total:.3f}', '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-pix_fmt', 'yuv420p',
                        '-c:a', 'aac', '-b:a', '192k', out], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-1500:])
    write(out, total, ratio, mix_rec); shutil.rmtree(tmp, ignore_errors=True); print(out, f'{total:.1f}s')


if __name__ == '__main__':
    main()
