#!/usr/bin/env python3
"""배경음악 곡마다 '보컬(또는 드롭·주선율)이 들어오는 초'를 잰다(12/11 사용자 "배경음악에서 노래가시작되는위치 … 웃긴게 시작될때 보컬이시작되잖아").

쓰는 법: python3 bgm_vocal.py [곡.mp3 ...] [--write]   (곡 없으면 episodes/assets/bgm.json 전부)
근거(docs/ref-dreamfilm/분석.md): 드림필름 3편이 같은 곡 ロクデナシ 'ただ声一つ'의 같은 보컬 입장(원곡 93.4초)을
  편마다 다른 곡 시작(80.85·88.48·90.89초)으로 끌어와 본론 동작이 시작되는 순간(12.55·4.92·2.51초)에 맞췄다.
재는 법
  - demucs --two-stems vocals 로 목소리 줄기를 떼고 0.05초 RMS(dB). 곡 전체 98분위보다 20dB 안 쪽이 0.3초 이어지면 '들어옴', 30dB 밑으로 0.5초 빠지면 '쉼'.
  - 목소리 줄기가 곡의 15% 미만이면 연주곡으로 보고, 전체 소리에서 2초 평균이 앞 2초보다 5dB 넘게 커져 2초 버티는 지점을 '드롭'으로 적는다.
결과: bgm.json 곡마다 vocal_in(초 목록, 앞에서부터), vocal_kind('vocal'|'drop'), vocal_note. --write 없으면 출력만.
쓰는 곳: make_short.py 'vocal_at'(완성본 펀치 초) → bgm_start = vocal_in[i] - vocal_at, gate.py bgm_vocal_fail(±0.3초).
"""
import json, os, subprocess, sys, tempfile
import numpy as np, librosa
REPO = '/Users/ram/programming/vibecoding/쇼츠'
BJ = f'{REPO}/episodes/assets/bgm.json'
SR = 22050; HOP = 0.05


def rms_db(y):
    h = int(HOP * SR)
    return 20 * np.log10(librosa.feature.rms(y=y, frame_length=2 * h, hop_length=h)[0] + 1e-9)


def entries(db, rel=20, hold=6, gap=10, floor=30):
    peak = np.percentile(db, 98); on = []; inside = False
    for i in range(len(db) - max(hold, gap)):
        if not inside and (db[i:i + hold] > peak - rel).all():
            on.append(round(i * HOP, 2)); inside = True
        elif inside and (db[i:i + gap] < peak - floor).all():
            inside = False
    return on, float(np.mean(db > peak - rel))


def drops(db, jump=5, w=40):
    out = []
    for i in range(w, len(db) - w):
        if (db[i:i + w].mean() - db[i - w:i].mean()) > jump and db[i:i + w].min() > db[i - w:i].mean() - 3:
            if not out or i * HOP - out[-1] > 4:
                out.append(round(i * HOP, 2))
    return out


def measure(path, tmp):
    subprocess.run(['demucs', '-d', 'cpu', '--two-stems', 'vocals', '-o', tmp, path], capture_output=True)
    stem = os.path.splitext(os.path.basename(path))[0]
    vp = f'{tmp}/htdemucs/{stem}/vocals.wav'
    y, _ = librosa.load(path, sr=SR, mono=True)
    full = rms_db(y)
    if os.path.exists(vp):
        v, _ = librosa.load(vp, sr=SR, mono=True)
        vdb = rms_db(v)
        on, share = entries(vdb)
        if share >= 0.15 and np.percentile(vdb, 98) > np.percentile(full, 98) - 15:
            return dict(vocal_in=on[:12], vocal_kind='vocal', vocal_note=f'demucs 목소리 줄기, 목소리 칸 {share:.0%}')
    d = drops(full)
    first = next((i * HOP for i, x in enumerate(full) if x > np.percentile(full, 98) - 20), 0)
    return dict(vocal_in=([round(first, 2)] + [x for x in d if x - first > 2])[:12], vocal_kind='drop',
                vocal_note='연주곡: 첫 소리 + 2초 평균이 앞보다 5dB 넘게 커지는 곳')


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    pool = json.load(open(BJ))
    files = a or [f'{REPO}/episodes/assets/{k}' for k in pool if not k.startswith('_')]
    tmp = tempfile.mkdtemp()
    for f in files:
        if not os.path.exists(f): print('없음', f); continue
        r = measure(f, tmp)
        print(os.path.basename(f), r['vocal_kind'], r['vocal_in'][:6], flush=True)
        k = os.path.basename(f)
        if '--write' in sys.argv and k in pool:
            pool = json.load(open(BJ)); pool[k].update(r)
            json.dump(pool, open(BJ, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
