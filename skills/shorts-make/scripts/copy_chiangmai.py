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
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
BOX_Y, BOX_H = 490, 990          # 참고 h-okDr6Al9A 실측: 영상 칸 y 27%~77%(608×1080 기준 272~832)
TITLE_Y = (240, 400)             # 두 줄 가운데 y(참고 10%~23%)
FD = os.path.expanduser('~/Library/Fonts/')
CAND = os.path.expanduser('~/programming/vibecoding/쇼츠/assets/fonts_cand/')
F_TITLE = CAND + 'GmarketSansTTFBold.ttf'
F_SUB = CAND + 'GmarketSansTTFBold.ttf'
YELLOW, WHITE, GREEN = (255, 222, 0), (255, 255, 255), (60, 255, 90)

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
    size = {'think': 62, 'narr': 50, 'say': 70, 'title': 112}[style]
    font = ImageFont.truetype(F_TITLE if style == 'title' else F_SUB, size)
    while font.getlength(text) > max_w and size > 30:
        size -= 2
        font = ImageFont.truetype(F_SUB, size)
    sw = {'think': 7, 'narr': 0, 'say': 8, 'title': 0}[style]
    l, t, r, b = font.getbbox(text, stroke_width=sw)
    pad = 24
    im = Image.new('RGBA', (r - l + pad * 2, b - t + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if style == 'narr':
        d.rounded_rectangle([pad - 14, pad - 10, im.width - pad + 14, im.height - pad + 10], 8, fill=(0, 0, 0, 225))
    color = {'think': YELLOW, 'narr': GREEN, 'say': WHITE}.get(style, WHITE)
    d.text((pad - l, pad - t), text, font=font, fill=color, stroke_width=sw, stroke_fill=(0, 0, 0))
    if style in ('think', 'narr'):  # 참고 속마음·상황 자막은 기울임
        sh = 0.18
        im = im.transform((im.width + int(im.height * sh), im.height), Image.AFFINE,
                          (1, sh, -im.height * sh, 0, 1, 0), Image.BICUBIC)
    return im


def base_png(title, path):
    im = Image.new('RGB', (W, H), (0, 0, 0))
    for i, line in enumerate(title):
        f = ImageFont.truetype(F_TITLE, 112)
        while f.getlength(line) > 980:
            f = ImageFont.truetype(F_TITLE, f.size - 4)
        d = ImageDraw.Draw(im)
        l, t, r, b = f.getbbox(line)
        d.text(((W - (r - l)) / 2 - l, TITLE_Y[i] - (b + t) / 2), line, font=f, fill=YELLOW if i == 0 else WHITE)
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
        parts, t, overlays = [], 0.0, []
        for i, s in enumerate(ep['segments']):
            o = os.path.join(tmp, f'seg{i:02d}.mp4')
            d = seg_video(ep, s, o, tmp)
            parts.append(o)
            for sub in s.get('subs', []):
                a, b, text, style = sub[:4]
                pos = sub[4] if len(sub) > 4 else {}
                png = os.path.join(tmp, f'sub{len(overlays):02d}.png')
                im = text_img(text, style)
                im.save(png)
                y = pos.get('y', BOX_Y + 70 if style != 'narr' else BOX_Y + BOX_H - 110)
                x = pos.get('x', W // 2)
                overlays.append((png, t + a, t + min(b, d), x - im.width // 2, y - im.height // 2))
            t += d
        total = t
        lst = os.path.join(tmp, 'l.txt')
        open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
        body = os.path.join(tmp, 'body.mp4')
        run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', body])
        base = os.path.join(tmp, 'base.png')
        base_png(ep['title'], base)
        inputs = ['-loop', '1', '-t', f'{total}', '-i', base, '-i', body]
        fc = f'[0][1]overlay=0:{BOX_Y}:shortest=1[v0]'
        for k, (png, a, b, x, y) in enumerate(overlays):
            inputs += ['-loop', '1', '-t', f'{total}', '-i', png]
            fc += f";[v{k}][{k + 2}]overlay={x}:{y}:enable='between(t,{a:.3f},{b:.3f})'[v{k + 1}]"
        vlast = f'[v{len(overlays)}]'
        n_in = len(overlays) + 2
        if ep.get('bgm'):
            inputs += ['-stream_loop', '-1', '-i', os.path.join(os.path.dirname(epdir), ep['bgm']) if not os.path.isabs(ep['bgm']) else ep['bgm']]
            fc += f";[{n_in}:a]atrim=0:{total},afade=t=out:st={total - 0.6}:d=0.6,volume={ep.get('bgm_db', -14)}dB,loudnorm=I=-14:TP=-1.5:LRA=7[a]"
        run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', fc, '-map', vlast] + (['-map', '[a]'] if ep.get('bgm') else []) +
            ['-t', f'{total}', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', '30', '-c:a', 'aac', '-b:a', '192k', ep['out']])
    if ep.get('bgm') and not ep.get('keep_src_audio'):   # 원본 소리(대개 틱톡 음원)를 통째로 빼고 음악만 → mix_check 'music_only' 기록
        import mix_check
        json.dump(dict(duration=round(total, 3), source_music_ratio=0.0, ratio_rule=mix_check.RULE, speech_lufs=-70.0,
                       bgm_lufs=round(mix_check.lufs(ep['out'], total), 2), music_only=True, note='원본 소리 전부 뺌(음원 저작권), 우리 음악만'),
                  open(ep['out'] + '.mix.json', 'w'), ensure_ascii=False)
    print(f"OUT {ep['out']} {total:.2f}s")


if __name__ == '__main__':
    main()
