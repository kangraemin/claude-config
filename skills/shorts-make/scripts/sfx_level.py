"""효과음 하나하나의 귀에 들리는 크기를 재서, 들어가는 자리의 원본 말소리보다 조금 작게 맞춘다.
(2026-12-02 사용자 "지퍼 소리가 저것만 큰데 왜 못 잡았음", "평균으로 재면 안 되지, 각 효과음별 음향을 재야지")
- 효과음 파일 크기: 귀 기준 크기(K 가중, 0.4초 순간 크기)의 최댓값. 같은 'norm' 폴더 파일도 -12~-34로 20dB 넘게 달랐다.
- 자리 크기: 원본(합치기 전) 소리에서 효과음이 울리는 순간(-0.3~+0.8초)의 0.4초 순간 크기 90% 값. 조용한 자리면 작게 나온다.
- 볼륨 = 자리 크기 - BELOW - 효과음 크기.
"""
import json, os, subprocess, re
import numpy as np

BELOW = 4.0   # 효과음 최대가 주변 말소리보다 이만큼 작게
MAX_OVER = 0.0  # 검사: 효과음 최대가 주변 말소리보다 크면 실패
_c = {}


def file_peak(f):
    """효과음 파일의 귀 기준 순간 크기 최댓값(LUFS)."""
    if f in _c:
        return _c[f]
    out = subprocess.run(['ffmpeg', '-nostats', '-i', f, '-af', 'apad=pad_dur=0.5,ebur128', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    ms = [float(x) for x in re.findall(r'M:\s*(-?[\d.]+)', out)]
    _c[f] = max(ms) if ms else -70.0
    return _c[f]


def _kweight(a, sr):
    from scipy.signal import lfilter
    # ITU-R BS.1770 K 가중(48kHz 계수)
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1, -1.99004745483398, 0.99007225036621]
    return lfilter(b2, a2, lfilter(b1, a1, a))


class Bed:
    """합치기 전 원본 소리(효과음·배경음악 없음)."""
    def __init__(self, path):
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', '48000', '-f', 'f32le', '-'],
                             capture_output=True).stdout
        self.sr = 48000
        k = _kweight(np.frombuffer(raw, np.float32).astype(float), self.sr)
        w, hop = int(0.4 * self.sr), int(0.1 * self.sr)
        e = np.array([(k[i:i + w] ** 2).mean() for i in range(0, max(1, len(k) - w), hop)])
        self.m = -0.691 + 10 * np.log10(e + 1e-12)
        self.hop = 0.1
        live = self.m[self.m > -40]
        self.overall = float(np.percentile(live, 90)) if len(live) else -23.0

    def around(self, t, pre=0.3, post=0.8):
        """효과음이 울리는 바로 그 순간(t-0.3 ~ t+0.8초) 원본 소리 크기 90% 값. 조용한 자리면 낮게 나온다.
        12/02 실측: '음… 글쎄' 뒤 무음(-26~-38) 0.6초에 지퍼 소리가 말소리 최대(-11)만큼 들어가 +25dB 튐.
        앞뒤 3초 말소리로 재면 '주변 말소리와 같음'으로 나와 못 잡았다."""
        a, b = int(max(0, t - pre) / self.hop), int((t + post) / self.hop)
        v = np.maximum(self.m[a:b], -45)
        return min(float(np.percentile(v, 90)), self.overall) if len(v) else self.overall


TRANS_BELOW = 2.0  # 순위 전환 소리: 영상 전체 말소리 크기보다 이만큼만 작게


def vol_for(f, t, bed, below=BELOW, transition=False):
    """효과음 f를 t초에 넣을 볼륨(배율)과 기록용 값.
    transition=True(순위 전환 컷 소리)면 그 자리 크기가 아니라 영상 전체 말소리(bed.overall) 기준으로 TRANS_BELOW만 작게.
    12/02 사용자 "순위바뀔때 아무런효과음없어 ?": 참고(돼지감자·동물 jYnf) 전환 소리는 말소리보다 2~3dB 작음.
    우리는 조용한 자리 기준 -4dB라 동물 편 딸깍이 -48dB(말소리 -10)로 들어가 안 들렸다."""
    pk = file_peak(f)
    if transition:
        sp, below = bed.overall, TRANS_BELOW
    else:
        sp = bed.around(t)
    db = sp - below - pk
    return 10 ** (db / 20), {'sfx_peak': round(pk, 1), 'speech': round(sp, 1), 'gain_db': round(db, 1),
                             'placed_peak': round(pk + db, 1)}


if __name__ == '__main__':
    import sys
    for f in sys.argv[1:]:
        print(f'{file_peak(f):6.1f}  {os.path.basename(f)}')
