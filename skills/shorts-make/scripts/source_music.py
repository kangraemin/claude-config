"""원본 영상에 자체 배경음악이 깔린 구간 찾기 (2026-12-02 사용자 "영상 자체 bgm이 있으면 우리 bgm 끄는 작업도 하라고").
1) demucs(htdemucs, --two-stems vocals, CPU)로 원본 소리를 목소리 / 나머지로 나눈다(원본 옆 <원본>.sep/ 에 한 번만 만들어 둔다).
2) 나머지 소리를 0.5초씩 잘라, 음이 있는 소리(스펙트럼 평탄도 < 0.45)이고 -50dBFS보다 크면 '음악'으로 본다.
   측정(Weekly Idol·Boys Planet 원본): 잡음·현장음 구간 평탄도 0.59~0.73, 방송 배경음악 구간 0.12~0.42.
   12/05부터 음이 없어도 -35dBFS 넘는 배경 소리(기계음·현장음)도 센다. 음악만 세다가 via1 모기 편에서 원본 기계음 위에 우리 음악을 깔았다.
3) make_short.py가 구간마다 음악 칸 비율을 보고 50% 이상이면 그 구간 우리 배경음악을 끈다(bgm_off 자동).
쓰기: python3 source_music.py <원본.mp4> [시작 끝]  → 0.5초 칸별 표시와 구간 음악 비율
"""
import json, os, subprocess, sys
import numpy as np

WIN = 0.5
FLAT_MAX = 0.45
BED_DB = -35  # 12/05 사용자 "비지엠이랑 자체배경이랑 좆같이겹치는데": 음이 없는 배경 소리(기계음·현장음·효과음)도 크면 원본 자체 배경이다.
# 실측(목소리 뺀 소리 0.5초 칸 중 -35dBFS 넘는 비율): via1 모기 원본 100%(배경 중앙 -26dB, 말소리와 1.7dB 차) / 배경음악 괜찮던 편 an-hide 15%·kp-illit 23%·kp-family 15%.
DB_MIN = -42  # 12/02 사용자 "동물쇼츠 첨 5위때 bgm 일부러안넣은거 ?": -50이면 -43dB로 거의 안 들리는 원본 음악에도 우리 배경음악을 꺼서 5위 구간이 음악 없이 나옴. -42면 동물 5위 39%(켜짐), 연예인 편 방송 음악 18/25구간(끔) 그대로.


def _sep(src):
    d = src + '.sep'
    nv = os.path.join(d, 'htdemucs', 'src', 'no_vocals.wav')
    if os.path.exists(nv) and os.path.getmtime(nv) >= os.path.getmtime(src):  # 12/09 babyjp: src를 다시 만들어도 옛 분리 결과를 써서 엉뚱한 칸이 음악으로 잡힘
        return nv
    if os.path.exists(nv):
        import shutil
        shutil.rmtree(d)
    os.makedirs(d, exist_ok=True)
    wav = os.path.join(d, 'src.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vn', '-ac', '2', '-ar', '44100', wav], check=True)
    subprocess.run(['uvx', '--from', 'demucs', '--with', 'torchaudio<2.6', '--with', 'soundfile', 'demucs', '-d', 'cpu',
                    '--two-stems', 'vocals', '-n', 'htdemucs', '-o', d, wav], check=True, capture_output=True)
    return nv


def music_mask(src):
    cache = src + f'.music{DB_MIN}bed{BED_DB}.json'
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
        # 음악(음이 있음) 또는 큰 배경 소리면 '원본 자체 배경'. 둘 다 우리 배경음악과 겹쳐 들린다(12/05).
        flags.append(1 if ((flat < FLAT_MAX and db > DB_MIN) or db > BED_DB) else 0)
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


def speech_level(src, s0, s1):
    """구간 말소리 크기(dB): 목소리만 떼어 낸 소리(vocals.wav)의 귀 기준 0.4초 크기 중 위쪽 75% 값.
    원본 여러 편을 이으면 편마다 말소리 크기가 8~10dB 달라 장면마다 소리가 튄다(12/02 kp 편 실측) → 구간마다 맞춘다."""
    _sep(src)
    import soundfile as sf
    from sfx_level import _kweight
    v = os.path.join(src + '.sep', 'htdemucs', 'src', 'vocals.wav')
    a, sr = sf.read(v, start=int(s0 * 44100), stop=int(s1 * 44100))
    a = a.mean(1) if a.ndim > 1 else a
    if sr != 48000:
        from scipy.signal import resample_poly
        a = resample_poly(a, 160, 147); sr = 48000
    k = _kweight(a, sr)
    w, h = int(0.4 * sr), int(0.1 * sr)
    m = np.array([-0.691 + 10 * np.log10((k[i:i + w] ** 2).mean() + 1e-12) for i in range(0, max(1, len(k) - w), h)])
    m = m[m > -50]
    return float(np.percentile(m, 75)) if len(m) else None
