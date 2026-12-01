#!/usr/bin/env python3
"""비교 3종을 한 영상으로 나란히 붙인다(왼쪽 1 참고 / 가운데 2 원본만 / 오른쪽 3 따라 만든 것).
소리는 기본 1·3을 왼쪽·오른쪽 귀로 나눠 넣는다(--audio ref|copy|raw|split).
사용: compare3.py ref.mp4 raw.mp4 copy.mp4 --out cmp3_<ID>.mp4
"""
import argparse, subprocess
ap = argparse.ArgumentParser()
ap.add_argument('ref'); ap.add_argument('raw'); ap.add_argument('copy')
ap.add_argument('--out', required=True); ap.add_argument('--audio', default='split')
a = ap.parse_args()
sc = 'scale=540:960:force_original_aspect_ratio=decrease,pad=540:960:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps=30'
fc = f'[0:v]{sc}[a];[1:v]{sc}[b];[2:v]{sc}[c];[a][b][c]hstack=inputs=3[v]'
if a.audio == 'split':
    fc += (';[0:a]aresample=44100,pan=mono|c0=0.5*c0+0.5*c1[l];[2:a]aresample=44100,pan=mono|c0=0.5*c0+0.5*c1[r];'
           '[l][r]join=inputs=2:channel_layout=stereo[o]')
    amap = '[o]'
else:
    amap = {'ref': '0:a', 'raw': '1:a', 'copy': '2:a'}[a.audio]
cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', a.ref, '-i', a.raw, '-i', a.copy, '-filter_complex', fc,
       '-map', '[v]', '-map', amap, '-shortest', '-c:v', 'libx264', '-crf', '23', '-pix_fmt', 'yuv420p',
       '-c:a', 'aac', '-b:a', '160k', a.out]
r = subprocess.run(cmd, capture_output=True, text=True)
if r.returncode:
    raise SystemExit(r.stderr[-1500:])
print(a.out)
