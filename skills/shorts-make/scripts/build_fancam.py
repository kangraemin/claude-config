#!/usr/bin/env python3
"""포맷 E(직캠 거의 그대로) 렌더러. 가로 직캠·얼빡직캠을 얼굴을 따라가는 세로 9:16으로 자르고 제목만 얹는다.

참고: 무슨 말이 필요해 LhDno5y_EbU(구독 1.8만에 82만, 18초, 세로 직캠 꽉 채움, 컷 0, 효과음 0, 배경음악 없음).
- 원본 소리만 쓴다. 우리 배경음악·효과음은 넣지 않는다(직캠은 노래 자체가 배경이다, 12/05 "비지엠이랑 자체배경이랑 겹치는데").
- 원본은 방송사 공식 직캠만(KBS Kpop·M2·SBSKPOP ZOOM·MBCkpop). 팬 직캠 금지.

쓰기: python3 build_fancam.py <에피소드.json>
에피소드: {"name","source","start","dur","out","title":["1줄","2줄"],"title_color2":[r,g,b],
          "credit":"Source: ...","title_y":210,"credit_y":1430,"title_until":3.0,
          "source_urls":{...}}
제목은 title_until초까지만 둔다. 직캠은 넓은 샷에서 얼굴이 화면 위쪽에 와서 제목이 얼굴을 가린다(12/05 카리나 편).
출처 줄은 끝까지 두되 y 1480 위(유튜브 버튼 자리 밖)에 둔다.
결과: out mp4 + <out>.track.json(초별 자른 x) + <out>.cues.json(글자 위치, gate용).
"""
import json
import os
import subprocess
import sys

import cv2
if not hasattr(cv2, 'CascadeClassifier'):  # opencv 5에서 빠짐. 4.x로 다시 돈다.
    os.execvp('uv', ['uv', 'run', '--no-project', '--with', 'opencv-python-headless<5', '--with', 'pillow', '--with', 'numpy',
                     '--with', 'soundfile', 'python', *sys.argv])
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FONT = '/System/Library/Fonts/Supplemental/Arial Black.ttf'
STEP = 0.2  # 얼굴 찾는 간격(초)
SMOOTH = 1.2  # 자른 창 움직임을 고르는 폭(초). 짧으면 흔들리고 길면 얼굴을 놓친다.


def probe(src):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                        '-of', 'json', src], capture_output=True, text=True)
    s = json.loads(r.stdout)['streams'][0]
    return s['width'], s['height']


def track(src, start, dur, sw, sh):
    """STEP초마다 얼굴 중심 x(원본 좌표). 앞 얼굴과 가까운 것을 고르고 못 찾으면 앞 값을 유지한다."""
    det = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    prof = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_profileface.xml')
    cap = cv2.VideoCapture(src)
    xs, prev, found = [], sw / 2, 0
    k = 640 / sw
    n = int(dur / STEP)
    for i in range(n):
        cap.set(cv2.CAP_PROP_POS_MSEC, (start + i * STEP) * 1000)
        ok, fr = cap.read()
        if not ok:
            xs.append(prev)
            continue
        g = cv2.cvtColor(cv2.resize(fr, None, fx=k, fy=k), cv2.COLOR_BGR2GRAY)
        faces = list(det.detectMultiScale(g, 1.1, 5, minSize=(40, 40)))
        if not faces:
            faces = list(prof.detectMultiScale(g, 1.1, 5, minSize=(40, 40)))
        if faces:
            # 얼빡직캠은 주인공 얼굴이 가장 크다. 크기와 앞 위치 거리를 같이 본다.
            def score(f):
                x, y, w, h = f
                cx = (x + w / 2) / k
                return w * h - 0.002 * (cx - prev) ** 2
            x, y, w, h = max(faces, key=score)
            cx = (x + w / 2) / k
            if i == 0 or abs(cx - prev) < sw * 0.35:
                prev = cx
                found += 1
        xs.append(prev)
    cap.release()
    a = np.array(xs)
    r = max(1, int(SMOOTH / STEP / 2))
    pad = np.pad(a, r, mode='edge')
    sm = np.convolve(pad, np.ones(2 * r + 1) / (2 * r + 1), mode='valid')
    return sm.tolist(), found / max(1, n)


def text_png(ep, path):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cues = []
    y = ep.get('title_y', 210)
    c2 = tuple(ep.get('title_color2', [255, 214, 0]))
    for i, line in enumerate(ep['title']):
        size = 78
        while True:
            f = ImageFont.truetype(ep.get('font', FONT), size)
            bw = d.textbbox((0, 0), line, font=f, stroke_width=8)
            if bw[2] - bw[0] <= W - 2 * 110 or size <= 40:
                break
            size -= 2
        x = (W - (bw[2] - bw[0])) // 2 - bw[0]
        d.text((x, y), line, font=f, fill=(255, 255, 255) if i == 0 else c2, stroke_width=8, stroke_fill=(0, 0, 0))
        cues.append({'kind': 'title', 'text': line, 'x0': x + bw[0], 'x1': x + bw[2], 'y0': y + bw[1], 'y1': y + bw[3]})
        y += (bw[3] - bw[1]) + 14
    im.save(path)
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if ep.get('credit'):
        f = ImageFont.truetype(ep.get('credit_font', '/System/Library/Fonts/Supplemental/Arial Bold.ttf'), 34)
        bw = d.textbbox((0, 0), ep['credit'], font=f, stroke_width=4)
        x = (W - (bw[2] - bw[0])) // 2
        cy = ep.get('credit_y', 1440)
        tb = max(c['y1'] for c in cues)
        if cy < tb + 14 and cy + 60 > cues[0]['y0']:  # 제목과 겹치면 제목 바로 아래로 내린다
            cy = tb + 14
        d.text((x, cy), ep['credit'], font=f, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))
        cues.append({'kind': 'credit', 'text': ep['credit'], 'x0': x, 'x1': x + bw[2] - bw[0], 'y0': cy, 'y1': cy + bw[3]})
    im.save(path.replace('.text.png', '.credit.png'))
    return cues


def vertical(ep, src, start, dur):
    out = ep['out']
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    png = out + '.text.png'
    cues = text_png(ep, png)
    json.dump({'texts': cues, 'renderer': 'build_fancam'}, open(out + '.cues.json', 'w'), ensure_ascii=False)
    fc = (f"[0:v]fps=30,transpose={ep['transpose']},scale={W}:{H}:flags=lanczos,setsar=1[v];"
          f"[v][1:v]overlay=0:0:enable='lt(t,{ep.get('title_until', dur)})'[v2];[v2][2:v]overlay=0:0,format=yuv420p[o];"
          f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,afade=t=in:d=0.05,afade=t=out:st={dur - 0.4:.2f}:d=0.4[a]")
    open(out + '.crop.txt', 'w').write(fc)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(start), '-t', str(dur), '-i', src, '-loop', '1', '-t', str(dur),
                    '-i', png, '-loop', '1', '-t', str(dur), '-i', png.replace('.text.png', '.credit.png'), '-/filter_complex', out + '.crop.txt',
                    '-map', '[o]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-c:a', 'aac', '-b:a', '192k',
                    '-ar', '48000', '-movflags', '+faststart', out], check=True)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import mix_check
    wav = out + '.src.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(start), '-t', str(dur), '-i', src, '-vn', '-ac', '2', '-ar', '44100', wav], check=True)
    ratio = mix_check.own_music(wav, dur)
    total = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', out],
                                 capture_output=True, text=True).stdout)
    mix_check.write(out, total, ratio, dict(bgm_off='직캠 노래가 원본 자체 배경'))
    print(f'원본 자체 배경 비율 {ratio:.0%}')
    print(out)


def main():
    __import__('sys').path.insert(0, '/Users/ram/.claude/skills/shorts-make/scripts'); __import__('speech_snap').ensure(sys.argv[1])  # 컷은 항상 문장 끝에서(12/05)
    ep = json.load(open(sys.argv[1]))
    src, start, dur = ep['source'], float(ep['start']), float(ep['dur'])
    sw, sh = probe(src)
    if ep.get('transpose'):  # 옆으로 누운 세로 원본(12/06 하지원 편): 세운 뒤 1080x1920으로 맞춘다. 얼굴 따라 자르기 없음.
        return vertical(ep, src, start, dur)
    cw = int(round(sh * W / H / 2) * 2)  # 원본 높이 전부 쓰고 폭만 9:16로 자른다(확대 없음)
    if cw >= sw:
        sys.exit('원본이 이미 세로다. 그대로 꽉 채우면 된다(이 스크립트 필요 없음).')
    xs, hit = track(src, start, dur, sw, sh)
    print(f'얼굴 찾은 비율 {hit:.0%}')
    if hit < 0.5:
        sys.exit('얼굴을 절반도 못 찾았다. 다른 구간을 고른다.')
    lefts = [int(min(max(x - cw / 2, 0), sw - cw)) for x in xs]
    out = ep['out']
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    json.dump({'step': STEP, 'crop_w': cw, 'left': lefts}, open(out + '.track.json', 'w'))
    # crop x를 시간식으로: 구간마다 선형 보간한 piecewise 식(ffmpeg crop은 t를 받는다)
    # crop x는 프레임마다 sendcmd로 준다. 긴 시간식은 ffmpeg 식 해석 깊이 한도(약 100)에 걸린다.
    cmd = out + '.cmd.txt'
    with open(cmd, 'w') as fh:
        for k in range(int(dur * 30) + 1):
            t = k / 30
            i = min(int(t / STEP), len(lefts) - 2)
            fr = min(1.0, (t - i * STEP) / STEP)
            fh.write(f"{t:.4f} crop x {int(round(lefts[i] + (lefts[i + 1] - lefts[i]) * fr))};\n")
    png = out + '.text.png'
    cues = text_png(ep, png)
    json.dump({'texts': cues, 'renderer': 'build_fancam'}, open(out + '.cues.json', 'w'), ensure_ascii=False)
    script = out + '.crop.txt'
    open(script, 'w').write(f"[0:v]fps=30,sendcmd=f='{cmd}',crop=w={cw}:h={sh}:x={lefts[0]}:y=0,scale={W}:{H}:flags=lanczos,setsar=1[v];"
                            f"[v][1:v]overlay=0:0:enable='lt(t,{ep.get('title_until', dur)})'[v2];[v2][2:v]overlay=0:0,format=yuv420p[o];"
                            f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,afade=t=in:d=0.05,afade=t=out:st={dur - 0.4:.2f}:d=0.4[a]")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(start), '-t', str(dur), '-i', src, '-loop', '1', '-t', str(dur),
                    '-i', png, '-loop', '1', '-t', str(dur), '-i', png.replace('.text.png', '.credit.png'), '-/filter_complex', script, '-map', '[o]', '-map', '[a]', '-c:v', 'libx264',
                    '-preset', 'medium', '-crf', '18', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart',
                    out], check=True)
    # 원본 자체 배경 비율을 재서 기록한다. 직캠은 노래가 깔려 있어 우리 배경음악을 넣지 않는다(mix_check가 본다).
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import mix_check
    wav = out + '.src.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(start), '-t', str(dur), '-i', src, '-vn', '-ac', '2', '-ar', '44100', wav], check=True)
    ratio = mix_check.own_music(wav, dur)
    total = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', out],
                                 capture_output=True, text=True).stdout)
    mix_check.write(out, total, ratio, dict(bgm_off='직캠 노래가 원본 자체 배경'))
    print(f'원본 자체 배경 비율 {ratio:.0%}')
    if ratio < 0.5:
        print('경고: 원본 배경 비율이 50% 미만이다. 노래 없는 구간을 골랐는지 본다.')
    print(out)


if __name__ == '__main__':
    main()
