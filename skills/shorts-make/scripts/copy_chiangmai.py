#!/usr/bin/env python3
"""안녕! 치앙마이 포맷(실제 영상 ↔ 같은 구도 흑백 선화 번갈아) 렌더러.
참고: 쇼츠 레포 docs/ref-chiangmai/분석.md (상위 8편, 평소 4.4만 대비 최대 4,000배).
  python3 copy_chiangmai.py episodes/cm-<이름>.json            → 완성 mp4
  python3 copy_chiangmai.py episodes/cm-<이름>.json --draw     → 선화가 없는 장면만 Codex로 그린다(원본 프레임+참고 선화 2장을 넣음)

에피소드 JSON
{ "src": "원본.mp4", "out": "완성.mp4",
  "title": ["노란 첫 줄", "흰 둘째 줄"],
  "bgm": "episodes/assets/bgm-x.mp3" | null, "bgm_db": -14, "keep_src_audio": false,
  "segments": [
    {"type":"real", "src":[0,2.2], "crop_y":250, "subs":[[0.0,2.2,"*주인 발견!*","narr"], [1.0,2.2,"(누구세요...?)","think"]]},
    {"type":"draw", "at":1.8, "crop_y":250, "img":"d1_draw.png", "dur":1.6, "zoom":[0.45,0.3,1.7], "scene":"Codex에 줄 장면 설명", "subs":[[0,1.6,"(…)","think"]]}
  ] }
subs 시각은 그 구간 시작 기준. 스타일 think(노랑+검정 테두리, 기울임, 속마음), narr(초록 글자+검정 박스, 상황 설명), say(흰 굵은 글씨, 사람 말).
x,y는 다섯 번째 값 {"x":540,"y":560}(완성 화면 기준 가운데). 기본 think y=영상 칸 위 70px, narr y=영상 칸 아래 쪽.
"""
import json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
BOX_Y, BOX_H = 490, 990          # 참고 h-okDr6Al9A 실측: 영상 칸 y 27%~77%(608×1080 기준 272~832)
TITLE_Y = (240, 400)             # 두 줄 가운데 y(참고 10%~23%)
FD = os.path.expanduser('~/Library/Fonts/')
CAND = os.path.expanduser('~/programming/vibecoding/쇼츠/assets/fonts_cand/')
F_TITLE = CAND + 'GmarketSansTTFBold.ttf'
# 자막 실측(12/06 사용자 "자막스타일도 정확하게 갖고와"): 참고 h-okDr6Al9A·XjgD4z_y4Ps·8LScP6M8EAo를 1080×1920로 키워 잼.
# - 속마음(think): 노랑 (249,255,46), 검정 테두리 얇게(약 4px)+그림자, 기울임, 글자 높이 57px → NanumGothic-ExtraBold 59
#   ("(한 입 거리가 많구만ㅋㅋㅋ)" 폭 716px). 기울임 넣고 후보 글꼴 맞대기에서 나눔고딕 ExtraBold가 가장 비슷.
# - 상황·사람 말(narr): 초록 (47,255,51) 글자 + 검정 둥근 상자, 기울이지 않음, 글자 높이 61px.
# - 자리: 고정 줄이 아니라 말하는 동물 머리 옆(편마다 x,y 지정). 한 줄.
# - 등장: 첫 프레임 작게 → 110% → 5프레임 동안 100%로 줄어듦(measure_subs 프레임별 폭 172→785→741→717→713).
F_SUB = FD + 'NanumGothic-ExtraBold.ttf'
YELLOW, WHITE, GREEN = (249, 255, 46), (255, 255, 255), (47, 255, 51)
TITLE_YELLOW = (255, 222, 0)
POP = [0.3, 1.10, 1.05, 1.03, 1.01]   # 첫 5프레임 배율, 그 뒤 1.0
SFX_DIR = os.path.expanduser('~/programming/vibecoding/쇼츠/episodes/assets/sfx/')

STYLE_DRAW_PROMPT = """Use your image generation tool to create ONE image and save it as a PNG file at the exact path given below (landscape, about 1.09:1).
Image 1 is a real video frame. Redraw THIS EXACT FRAME as a funny black-and-white cartoon/manga line drawing:
- Keep the same composition, camera angle, object positions and background layout as image 1 so it looks like the video frame turned into a drawing.
- Pure white background, clean bold black ink outlines only, no gray shading, no color, no screentone fill.
- Copy the line-art style of images 2 and 3 (style reference only; ignore their content). Do NOT copy their text.
- Absolutely no text, letters, speech bubbles or captions anywhere in the image.
- Make the animals' faces and body language exaggerated and comedic as described below, and add manga effect marks (sweat drops, ?/! marks, wobble lines, speed lines) where described.
"""


def run(cmd):
    subprocess.run(cmd, check=True)


def text_img(text, style, max_w=1000):
    from PIL import ImageFilter
    size = {'think': 59, 'narr': 60, 'say': 64}[style]
    font = ImageFont.truetype(F_SUB, size)
    while max(font.getlength(x) for x in text.split('\n')) > max_w and size > 30:   # 12/10 '\n'이면 두 줄(긴 대사가 30px까지 줄어들던 것)
        size -= 2
        font = ImageFont.truetype(F_SUB, size)
    sw = {'think': 4, 'narr': 0, 'say': 5}[style]
    ml = '\n' in text
    _d0 = ImageDraw.Draw(Image.new('RGBA', (8, 8)))
    l, t, r, b = (int(v) for v in (_d0.multiline_textbbox((0, 0), text, font=font, stroke_width=sw, align='center', spacing=10) if ml else font.getbbox(text, stroke_width=sw)))
    pad = 30
    im = Image.new('RGBA', (r - l + pad * 2, b - t + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    color = {'think': YELLOW, 'narr': GREEN, 'say': WHITE}[style]
    if style == 'narr':
        d.rounded_rectangle([pad - 18, pad - 14, im.width - pad + 18, im.height - pad + 14], 16, fill=(0, 0, 0, 235))
    else:   # 참고 노랑 자막 뒤 옅은 그림자
        sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((pad - l + 3, pad - t + 4), text, font=font, fill=(0, 0, 0, 170), stroke_width=sw + 2, stroke_fill=(0, 0, 0, 170), **({'align': 'center', 'spacing': 10} if ml else {}))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(3)))
        d = ImageDraw.Draw(im)
    d.text((pad - l, pad - t), text, font=font, fill=color, stroke_width=sw, stroke_fill=(0, 0, 0), **({'align': 'center', 'spacing': 10} if ml else {}))
    if style == 'think':  # 참고 속마음 자막만 기울임(초록 상자 글자는 똑바로)
        k = 0.18
        im = im.transform((im.width + int(im.height * k), im.height), Image.AFFINE,
                          (1, k, -im.height * k, 0, 1, 0), Image.BICUBIC)
    return im


def sfx_gain(path, ss, target):
    """효과음 한 개의 최대 순간 크기(LUFS M)를 재서 target이 되도록 dB를 돌려준다."""
    import re   # 짧은 소리는 0.4초 창이 안 차서 -120이 나온다 → 뒤에 0.5초 무음을 붙여 잰다(sfx_level.file_peak와 같은 법)
    r = subprocess.run(['ffmpeg', '-nostats', '-ss', f'{ss}', '-i', path, '-t', '2', '-af', 'apad=pad_dur=0.5,ebur128', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    ms = [float(x) for x in re.findall(r'M:\s*(-?[\d.]+)', r)]
    ms = [m for m in ms if m > -70]
    pk = re.findall(r'max_volume:\s*(-?[\d.]+)', subprocess.run(['ffmpeg', '-ss', f'{ss}', '-i', path, '-t', '2', '-af', 'volumedetect', '-f', 'null', '-'],
                                                               capture_output=True, text=True).stderr)
    # 쾅처럼 0.1초짜리 소리는 0.4초 평균이 낮게 나와 +30dB가 됐다(12/06) → 파형 최대가 -3dBFS를 넘지 않게 상한
    return min(target - (max(ms) if ms else -20), -3 - float(pk[0]) if pk else 0)


def base_png(title, path, credit='', gap=14, draw_credit=True):
    """제목 두 줄 + 출처 줄. 12/08 사용자 "겹치자나": 출처 줄이 제목 둘째 줄 아래 끝에 붙어 겹쳤다.
    출처 줄은 제목 아래 끝과 영상 칸 위 사이에 두고, 자리가 모자라면 제목 두 줄을 그만큼 위로 올린다(겹치면 렌더 거부)."""
    im = Image.new('RGB', (W, H), (0, 0, 0)); d = ImageDraw.Draw(im)
    lines = []
    for i, line in enumerate(title):
        f = ImageFont.truetype(F_TITLE, 112)
        while f.getlength(line) > 980:
            f = ImageFont.truetype(F_TITLE, f.size - 4)
        l, t, r, b = f.getbbox(line)
        lines.append([line, f, (W - (r - l)) / 2 - l, TITLE_Y[i] - (b + t) / 2, t, b, i])
    cf = None
    if credit:   # 화면 출처 줄: 제목 바로 아래(영상 칸 위) 작은 한 줄(사용자 12/08 "위에 제목 밑에 넣어, 저기 넣으니 안 보임")
        cf = ImageFont.truetype(F_SUB, 30)
        while cf.getlength(credit) > 960 and cf.size > 20:
            cf = ImageFont.truetype(F_SUB, cf.size - 2)
        cl, ct, cr, cb = cf.getbbox(credit)
        ch = cb - ct + 4                                   # 테두리 2px 위아래
        bottom = max(y + bb for _, _, _, y, _, bb, _ in lines)   # 제목 글자 아래 끝(ㅋ 받침 포함)
        need = bottom + gap + ch + 10 - BOX_Y              # 제목-출처 gap(기본 14px, 편 json credit_gap), 출처-영상 10px
        if need > 0:
            for x in lines: x[3] -= need
            bottom -= need
        cy = bottom + gap + 2 - ct
        if min(y + tt for _, _, _, y, tt, _, _ in lines) < 20: raise SystemExit('제목·출처 줄이 화면 위로 넘침')
    for line, f, x, y, t, b, i in lines:
        d.text((x, y), line, font=f, fill=TITLE_YELLOW if i == 0 else WHITE)
    if cf:
        assert cy + ct - 2 >= bottom + 10 and cy + cb + 2 <= BOX_Y - 6, '출처 줄이 제목·영상과 겹침'
        if draw_credit:
            d.text(((W - (cr - cl)) / 2 - cl, cy), credit, font=cf, fill=(235, 235, 235), stroke_width=2, stroke_fill=(0, 0, 0))
    im.save(path)
    return (cy, cf.size) if cf else None


def credit_png(credit, cy, size, path):
    """구간별 출처 줄(12/09 사용자 "영상바뀔때마다 바꾸라고"): base_png가 잡은 높이·글자 크기 그대로 투명 그림 한 장."""
    cf = ImageFont.truetype(F_SUB, size)
    while cf.getlength(credit) > 960 and cf.size > 20:
        cf = ImageFont.truetype(F_SUB, cf.size - 2)
    im = Image.new('RGBA', (W, BOX_Y), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    cl, ct, cr, cb = cf.getbbox(credit)
    d.text(((W - (cr - cl)) / 2 - cl, cy), credit, font=cf, fill=(235, 235, 235), stroke_width=2, stroke_fill=(0, 0, 0))
    im.save(path)


def seg_video(ep, s, out, tmp):
    if s['type'] == 'real':
        a, b = s['src']
        if s.get('zoom'):   # 실제 장면 확대: 원본(1080 폭) 픽셀 가운데 cx,cy, 배율 z (원본 1080p 이상일 때만, 첫 2초 훅용)
            cx, cy, z = s['zoom']
            cw, ch = int(1080 / z) // 2 * 2, int(BOX_H / z) // 2 * 2
            crop = f"crop={cw}:{ch}:{max(0, int(cx - cw / 2))}:{max(0, int(cy - ch / 2))},scale=1080:{BOX_H}:flags=lanczos"
        else:
            crop = f"crop=1080:{BOX_H}:0:{s.get('crop_y', 0)}"
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a}', '-t', f'{b - a}', '-i', ep['src'], '-an',
             '-vf', f"{crop},fps=30,setsar=1", '-c:v', 'libx264', '-crf', '16', out])
        return b - a
    img = Image.open(s['img']).convert('RGB')
    cx, cy, z = s.get('zoom', [0.5, 0.5, 1.0])
    # 칸 비율(1080×990)로 자른 뒤 z배 확대한 창을 잡는다. 1.0→1.06 천천히 밀어 들어감
    ar = W / BOX_H
    cw = min(img.width, img.height * ar) / z
    ch = cw / ar
    x0 = min(max(cx * img.width - cw / 2, 0), img.width - cw)
    y0 = min(max(cy * img.height - ch / 2, 0), img.height - ch)
    crop = img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W * 2, BOX_H * 2), Image.LANCZOS)
    p = os.path.join(tmp, os.path.basename(out) + '.png')
    crop.save(p)
    dur = s['dur']
    n = int(dur * 30)
    run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-i', p, '-t', f'{dur}', '-vf',
         f"zoompan=z='1+0.06*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{BOX_H}:fps=30,setsar=1",
         '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out])
    return dur


def draw_missing(ep, epdir):
    sty = [os.path.join(epdir, x) for x in ep.get('style_refs', [])]
    jobs = []
    for i, s in enumerate(ep['segments']):
        if s['type'] != 'draw' or os.path.exists(s['img']):
            continue
        fr = s['img'][:-4] + '_frame.png'
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f"{s['at']}", '-i', ep['src'], '-frames:v', '1',
             '-vf', f"crop=1080:{BOX_H}:0:{s.get('crop_y', 0)}", fr])
        prompt = STYLE_DRAW_PROMPT + f"Scene description: {s['scene']}\nSave the final PNG to: {os.path.abspath(s['img'])}\n"
        cmd = ['codex', 'exec', '--skip-git-repo-check', '-s', 'danger-full-access', '-C', os.path.dirname(os.path.abspath(s['img'])), '-i', fr]
        for x in sty:
            cmd += ['-i', x]
        jobs.append(subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=open(s['img'] + '.log', 'w'), stderr=subprocess.STDOUT))
        jobs[-1].stdin.write(prompt.encode()); jobs[-1].stdin.close()
    for j in jobs:
        j.wait(timeout=1200)
    miss = [s['img'] for s in ep['segments'] if s['type'] == 'draw' and not os.path.exists(s['img'])]
    print('DRAW 남은 그림 없음' if not miss else f'DRAW 실패 {miss}')


def main():
    ep_path = sys.argv[1]
    ep = json.load(open(ep_path))
    global BOX_Y, BOX_H   # 편마다 영상 칸 위치·높이(기본 490/990, 12/08 cm5는 영상 높이 60% 이상으로 키움)
    BOX_Y, BOX_H = ep.get('box_y', BOX_Y), ep.get('box_h', BOX_H)
    epdir = os.path.dirname(os.path.abspath(ep_path))
    work = os.path.expanduser(ep['work'])
    for s in ep['segments']:
        if s['type'] == 'draw':
            s['img'] = os.path.join(work, s['img'])
    ep['src'] = os.path.join(work, ep['src'])
    ep['out'] = os.path.join(work, ep['out'])
    if '--draw' in sys.argv:
        ep['style_refs'] = [os.path.join(work, x) for x in ep.get('style_refs', [])]
        return draw_missing(ep, work)
    with tempfile.TemporaryDirectory() as tmp:
        parts, t, overlays, sfxs, reals, seg_credits = [], 0.0, [], [], [], []
        for i, s in enumerate(ep['segments']):
            o = os.path.join(tmp, f'seg{i:02d}.mp4')
            d = seg_video(ep, s, o, tmp)
            parts.append(o)
            if s.get('credit'): seg_credits.append((s['credit'], t, t + d))
            if s['type'] == 'real':
                reals.append((s['src'][0], s['src'][1], t))
            for sub in s.get('subs', []):
                a, b, text, style = sub[:4]
                pos = sub[4] if len(sub) > 4 else {}
                png = os.path.join(tmp, f'sub{len(overlays):02d}.png')
                im = text_img(text, style)
                y = pos.get('y', BOX_Y + 120 if style != 'narr' else BOX_Y + BOX_H - 110)
                x = pos.get('x', W // 2)
                t0, t1 = t + a, t + min(b, d)
                for k, z in enumerate(POP if pos.get('pop', True) else []):   # 등장 튀어나옴(참고 실측)
                    pz = os.path.join(tmp, f'sub{len(overlays):03d}.png')
                    iz = im.resize((max(2, int(im.width * z)), max(2, int(im.height * z))), Image.LANCZOS); iz.save(pz)
                    overlays.append((pz, t0 + k / 30, t0 + (k + 1) / 30 - 0.001, x - iz.width // 2, y - iz.height // 2))
                png = os.path.join(tmp, f'sub{len(overlays):03d}.png'); im.save(png)
                overlays.append((png, t0 + (len(POP) / 30 if pos.get('pop', True) else 0), t1, x - im.width // 2, y - im.height // 2))
            # 효과음: 실제→선화 전환마다 쾅(참고 6편 중 5편, 전환 ±0.15초) + 구간 안 웃긴 소리
            if s['type'] == 'draw' and ep.get('draw_hit') and i > 0:
                sfxs.append((ep['draw_hit'], t + ep.get('draw_hit_off', 0.0), 'real→선화 전환 쾅'))
            for x_ in s.get('sfx', []):
                sfxs.append((x_[0], t + x_[1], x_[2] if len(x_) > 2 else ''))
            t += d
        total = t
        lst = os.path.join(tmp, 'l.txt')
        open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
        body = os.path.join(tmp, 'body.mp4')
        run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', body])
        base = os.path.join(tmp, 'base.png')
        if seg_credits:   # 구간마다 그 구간 원본 출처 한 줄(가장 긴 줄로 제목 자리를 잡고 그림은 구간별로 덮음)
            longest = max((c for c, _, _ in seg_credits), key=len)
            cy, csz = base_png(ep['title'], base, longest, ep.get('credit_gap', 14), draw_credit=False)
            for k, (c, a, b) in enumerate(seg_credits):
                cp = os.path.join(tmp, f'credit{k:02d}.png'); credit_png(c, cy, csz, cp)
                overlays.insert(0, (cp, a, b - 0.001 if k < len(seg_credits) - 1 else b, 0, 0))
        else:
            base_png(ep['title'], base, ep.get('credit', ''), ep.get('credit_gap', 14))
        inputs = ['-loop', '1', '-t', f'{total}', '-i', base, '-i', body]
        fc = f'[0][1]overlay=0:{BOX_Y}:shortest=1[v0]'
        for k, (png, a, b, x, y) in enumerate(overlays):
            inputs += ['-loop', '1', '-t', f'{total}', '-i', png]
            fc += f";[v{k}][{k + 2}]overlay={x}:{y}:enable='between(t,{a:.3f},{b:.3f})'[v{k + 1}]"
        vlast = f'[v{len(overlays)}]'
        n_in = len(overlays) + 2
        bgm_lufs = -14.0
        speech_lufs = None
        if ep.get('bgm') and ep.get('src_audio'):   # 12/08 gate mix_check: 음악이 말소리보다 5dB 작아야 함 → 실제 구간 원본 소리를 먼저 재서 음악 목표를 정한다
            import mix_check
            sa = os.path.join(work, ep['src_audio'])
            li = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', subprocess.run(['ffmpeg', '-nostats', '-i', sa, '-vn', '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr)[-1])
            sg = ep.get('src_lufs', -17) - li
            ins, fcs, labs = [], '', []
            for j, (a, b, at) in enumerate(reals):
                ins += ['-ss', f'{a}', '-t', f'{b - a}', '-i', sa]
                fcs += f"[{j}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={sg:.1f}dB,adelay={int(at * 1000)}|{int(at * 1000)}[r{j}];"
                labs.append(f'[r{j}]')
            sp = os.path.join(tmp, 'speech.wav')
            run(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', fcs + ''.join(labs) + f'amix=inputs={len(labs)}:normalize=0:duration=longest[o]', '-map', '[o]', '-t', f'{total}', sp])
            speech_lufs = mix_check.lufs(sp, total)
            bgm_lufs = speech_lufs - ep.get('bgm_below', 5.0)
            print(f'MIX 말소리 {speech_lufs:.1f} LUFS → 음악 목표 {bgm_lufs:.1f} LUFS')
        if ep.get('bgm'):
            inputs += ['-ss', f"{ep.get('bgm_ss', 0)}", '-stream_loop', '-1', '-i', os.path.join(os.path.dirname(epdir), ep['bgm']) if not os.path.isabs(ep['bgm']) else ep['bgm']]
            fc += f";[{n_in}:a]atrim=0:{total},afade=t=out:st={total - 0.6}:d=0.6,volume={ep.get('bgm_db', -14)}dB,loudnorm=I={bgm_lufs}:TP=-1.5:LRA=7[bg]"
            mix = ['[bg]']
            # 참고는 실제 장면에서 원본 소리(비명·숨소리)를 살리고 선화에선 끈다(곡 빼고 남은 소리 실측, 12/06)
            if ep.get('src_audio'):
                sa = os.path.join(work, ep['src_audio'])
                li = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', subprocess.run(['ffmpeg', '-nostats', '-i', sa, '-vn', '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr)[-1])
                sg = ep.get('src_lufs', -17) - li
                k0 = n_in + 1
                for j, (a, b, at) in enumerate(reals):
                    inputs += ['-ss', f'{a}', '-t', f'{b - a}', '-i', sa]
                    fc += f";[{k0 + j}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={sg:.1f}dB,afade=t=in:d=0.03,afade=t=out:st={b - a - 0.05:.3f}:d=0.05,adelay={int(at * 1000)}|{int(at * 1000)}[r{j}]"
                    mix.append(f'[r{j}]')
                print(f'SRC 원본 소리 {len(reals)}구간 {sg:+.1f}dB (원본 {li} LUFS → {ep.get("src_lufs", -17)})')
                n_in += len(reals)
            for j, (name, at, why) in enumerate(sfxs):   # 이름@시작초 (파일 앞부분 건너뜀)
                f, _, ss = name.partition('@'); ss = float(ss or 0)
                fp = f if os.path.isabs(f) else SFX_DIR + f
                fp = fp if os.path.splitext(fp)[1] else fp + '.mp3'
                g = sfx_gain(fp, ss, ep.get('sfx_lufs', -10))   # 참고: 쾅 순간이 음악보다 약 4dB 큼(-14 → -10)
                inputs += ['-ss', f'{ss}', '-t', '2', '-i', fp]
                fc += f";[{n_in + 1 + j}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={g:.1f}dB,adelay={int(at * 1000)}|{int(at * 1000)}[s{j}]"
                mix.append(f'[s{j}]')
                print(f'SFX {at:5.2f}s {name} {g:+.1f}dB {why}')
            fc += f";{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=first,alimiter=limit=0.7:level=0[a]" if len(mix) > 1 else ";[bg]anull[a]"
        run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', fc, '-map', vlast] + (['-map', '[a]'] if ep.get('bgm') else []) +
            ['-t', f'{total}', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', '30', '-fps_mode', 'cfr',
             '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', ep['out']])
        if ep.get('bgm'): __import__('std_av').finalize(ep['out'])   # 12/10 2-pass 음량(EBU R128)·형식 확인
    if ep.get('bgm') and ep.get('src_audio') and speech_lufs is not None:
        import mix_check
        json.dump(dict(duration=round(total, 3), source_music_ratio=0.0, ratio_rule=mix_check.RULE, speech_lufs=round(speech_lufs, 2),
                       bgm_lufs=round(bgm_lufs, 2), note='실제 구간 원본 소리 + 음악(말소리보다 5dB 작게)'), open(ep['out'] + '.mix.json', 'w'), ensure_ascii=False)
    if ep.get("bgm") and not ep.get("keep_src_audio") and not ep.get("src_audio"):   # 원본 소리(대개 틱톡 음원)를 통째로 빼고 음악만 → mix_check 'music_only' 기록
        import mix_check
        json.dump(dict(duration=round(total, 3), source_music_ratio=0.0, ratio_rule=mix_check.RULE, speech_lufs=-70.0,
                       bgm_lufs=round(mix_check.lufs(ep['out'], total), 2), music_only=True, note='원본 소리 전부 뺌(음원 저작권), 우리 음악만'),
                  open(ep['out'] + '.mix.json', 'w'), ensure_ascii=False)
    print(f"OUT {ep['out']} {total:.2f}s")


if __name__ == '__main__':
    main()
