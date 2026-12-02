"""원본 영상에 자체 배경음악이 깔린 구간 찾기 (2026-12-02 사용자 "영상 자체 bgm이 있으면 우리 bgm 끄는 작업도 하라고").
1) demucs(htdemucs, --two-stems vocals, CPU)로 원본 소리를 목소리 / 나머지로 나눈다(원본 옆 <원본>.sep/ 에 한 번만 만들어 둔다).
2) 나머지 소리를 0.5초씩 잘라, 음이 있는 소리(스펙트럼 평탄도 < 0.45)이고 -50dBFS보다 크면 '음악'으로 본다.
   측정(Weekly Idol·Boys Planet 원본): 잡음·현장음 구간 평탄도 0.59~0.73, 방송 배경음악 구간 0.12~0.42.
3) make_short.py가 구간마다 음악 칸 비율을 보고 50% 이상이면 그 구간 우리 배경음악을 끈다(bgm_off 자동).
쓰기: python3 source_music.py <원본.mp4> [시작 끝]  → 0.5초 칸별 표시와 구간 음악 비율
"""
import json, os, subprocess, sys
import numpy as np

WIN = 0.5
FLAT_MAX = 0.45
DB_MIN = -50


def _sep(src):
    d = src + '.sep'
    nv = os.path.join(d, 'htdemucs', 'src', 'no_vocals.wav')
    if os.path.exists(nv):
        return nv
    os.makedirs(d, exist_ok=True)
    wav = os.path.join(d, 'src.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vn', '-ac', '2', '-ar', '44100', wav], check=True)
    subprocess.run(['uvx', '--from', 'demucs', '--with', 'torchaudio<2.6', '--with', 'soundfile', 'demucs', '-d', 'cpu',
                    '--two-stems', 'vocals', '-n', 'htdemucs', '-o', d, wav], check=True, capture_output=True)
    return nv


def music_mask(src):
    cache = src + '.music.json'
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(src):
        return json.load(open(cache))
    import soundfile as sf
    a, sr = sf.read(_sep(src))
    a = a.mean(1) if a.ndim > 1 else a
    w = int(sr * WIN)
    f = np.fft.rfftfreq(w, 1 / sr)
    band = (f > 80) & (f < 5000)
    flags = []
    for i in range(0, len(a) - w + 1, w):
        x = a[i:i + w]
        db = 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)
        S = np.abs(np.fft.rfft(x * np.hanning(w)))[band] + 1e-9
        flat = float(np.exp(np.log(S).mean()) / S.mean())
        flags.append(1 if (flat < FLAT_MAX and db > DB_MIN) else 0)
    json.dump(flags, open(cache, 'w'))
    return flags


def music_ratio(src, s0, s1):
    m = music_mask(src)
    a, b = int(s0 / WIN), max(int(s0 / WIN) + 1, int(s1 / WIN))
    part = m[a:b]
    return sum(part) / len(part) if part else 0.0


if __name__ == '__main__':
    src = sys.argv[1]
    m = music_mask(src)
    print(''.join('■' if x else '·' for x in m))
    if len(sys.argv) > 3:
        print(f'음악 비율 {music_ratio(src, float(sys.argv[2]), float(sys.argv[3])):.0%}')
