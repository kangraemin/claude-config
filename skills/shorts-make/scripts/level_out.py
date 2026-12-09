"""완성 쇼츠의 장면별 소리 크기 맞추기(2026-12-02 사용자 "소리는 ?", 다섯 편 실측 초당 크기가 -7.5~-37dB로 튐).
렌더러가 make_short.py가 아닌 편(vb1_build·copy_gukppong_nm1·copy_krabroad_fr3)에도 쓴다.
dynaudnorm: 0.3초 칸, 앞뒤 약 1.5초로 부드럽게 → 음절이 아니라 장면 단위 크기만 맞춘다. 최대 +18dB(g=15·m=4는 숨바꼭질 편 퍼짐 11.6→10.7dB로 거의 안 바뀜, g=5·m=8은 -28dB 구멍이 -17로).
그 뒤 loudnorm -14 LUFS. 영상은 그대로 복사.
쓰기: python3 level_out.py out.mp4 [--check]  → 바꾸기 전후 초당 크기(LUFS) 퍼짐(p10~p90)을 찍는다.
"""
import os, re, subprocess, sys, shutil, tempfile
import numpy as np


def per_sec(path):
    """초마다 순간 크기(0.4초 창, LUFS)의 가운데값."""
    r = subprocess.run(['ffmpeg', '-nostats', '-i', path, '-vn', '-af',
                        'ebur128=metadata=1,ametadata=print:key=lavfi.r128.M', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    t, out = None, {}
    for ln in r.splitlines():
        m = re.search(r'pts_time:([\d.]+)', ln)
        if m: t = float(m.group(1)); continue
        m = re.search(r'lavfi.r128.M=(-?[\d.]+)', ln)
        if m and t is not None: out.setdefault(int(t), []).append(float(m.group(1)))
    s = np.array([np.median(v) for k, v in sorted(out.items()) if k > 0])
    return s[s > -45]


def spread(path):
    s = per_sec(path)
    if not len(s): return float('nan'), float('nan')   # 들리는 초가 없음 — gate가 '소리 없음'으로 떨어뜨린다(예전엔 여기서 죽어 --all이 빠진 채널을 못 알렸다)
    return np.percentile(s, 10), np.percentile(s, 90)


def true_peak(path):
    """완성본 최대(dBTP). av_check 기준 -1 넘으면 실패."""
    r = subprocess.run(['ffmpeg', '-nostats', '-i', path, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    m = re.findall(r'Peak:\s*(-?[\d.]+|-inf)\s*dBFS', r)
    return float(m[-1]) if m and m[-1] != '-inf' else -99.0


def level(path):
    tmp = tempfile.mktemp(suffix='.mp4', dir=os.path.dirname(os.path.abspath(path)))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-c:v', 'copy', '-af',
                    'dynaudnorm=f=300:g=5:p=0.9:m=8:s=0,loudnorm=I=-14:TP=-1.5:LRA=7,aresample=48000,alimiter=limit=0.6:level=false:attack=1:release=50',
                    '-c:a', 'aac', '-b:a', '192k', tmp], check=True)
    shutil.move(tmp, path)


if __name__ == '__main__':
    p = sys.argv[1]
    a = spread(p)
    if '--check' not in sys.argv:
        level(p)
    b = spread(p)
    tp = true_peak(p)
    print(f'최대 {tp:.1f}dBTP' + ('  ← -1 넘음, 실패' if tp > -1 else ''))
    if tp > -1: sys.exit(1)
    print(f'{os.path.basename(p)}  전 p10~p90 {a[0]:.1f}~{a[1]:.1f} ({a[1]-a[0]:.1f}dB)  후 {b[0]:.1f}~{b[1]:.1f} ({b[1]-b[0]:.1f}dB)')
