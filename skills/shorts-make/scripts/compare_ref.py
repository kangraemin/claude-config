#!/usr/bin/env python3
"""참고 쇼츠와 우리 완성본을 같은 크기로 나란히 놓은 비교판을 만든다(12/01 "퀄리티 차이" 교정에서 차이를 찾은 방법).

  compare_ref.py <참고.mp4> <우리.mp4> --out cmp.jpg [--ref-t 2,6.5,9.5,...] [--our-t 3.5,5.5,...] [-n 6]

- 시각을 안 주면 각 영상에서 고르게 n장을 뽑는다.
- 윗줄 참고, 아랫줄 우리. 둘 다 540x960으로 맞춘다(크기가 달라야 글씨 크기 차이가 보인다).
- 결과를 Read로 보고 제목 띠·순위 목록·자막(글꼴·테두리·그림자·상자·색·위치)을 칸마다 비교한다.
"""
import shutil, argparse, subprocess, tempfile, os

ap = argparse.ArgumentParser()
ap.add_argument('ref'); ap.add_argument('ours'); ap.add_argument('--out', required=True)
ap.add_argument('--ref-t'); ap.add_argument('--our-t'); ap.add_argument('-n', type=int, default=6)
a = ap.parse_args()


def dur(f):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f],
                                capture_output=True, text=True).stdout.strip())


def times(f, given):
    if given:
        return [float(x) for x in given.split(',')]
    d = dur(f)
    return [d * (i + 0.5) / a.n for i in range(a.n)]


tmp = tempfile.mkdtemp()
rows = []
for tag, f, ts in (('r', a.ref, times(a.ref, a.ref_t)), ('o', a.ours, times(a.ours, a.our_t))):
    pngs = []
    for i, t in enumerate(ts):
        p = f'{tmp}/{tag}{i}.png'
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', f, '-frames:v', '1',
                        '-vf', 'scale=540:960:flags=lanczos', p], check=True)
        pngs.append(p)
    row = f'{tmp}/{tag}.png'
    args = sum([['-i', p] for p in pngs], [])
    if len(pngs) == 1:  # -n 1이면 hstack이 안 된다(12/05)
        shutil.copy(pngs[0], row)
    else:
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *args, '-filter_complex', f'hstack={len(pngs)}', row], check=True)
    rows.append(row)
subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', rows[0], '-i', rows[1], '-filter_complex',
                'vstack=2', a.out], check=True)
print('OK', a.out)
