#!/usr/bin/env python3
"""완성 쇼츠 자동 검사: 세로 가운데 배치, 자막, 효과음.

쓰는 법: python3 qa_short.py <완성.mp4> [--sheet 자막장면.jpg]
- make_short.py가 남긴 <완성>.cues.json(효과음·자막·내레이션 시각)을 같이 읽는다.
- 실패 항목이 하나라도 있으면 종료 코드 1. 경고는 사람이(Claude가) 장면 모음을 보고 판단한다.

효과음 검사 근거(herk-edit-kit short-form-edit + 사용자 교정 "효과음이 뜬금없이 들어간다"):
- 효과음 파일 앞 무음이 길면 넣은 순간보다 늦게 들려 뜬금없어진다 → 앞 무음 60ms 넘으면 실패.
- 효과음은 화면 사건(컷, 큰 움직임) 또는 말(자막·내레이션 시작)에 붙어야 한다 → 둘 다 없으면 실패.
- 원본 소리로 시작하는 장르(K팝·드라마)는 첫 0.8초 효과음 금지.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np

FPS = 10
GW, GH = 72, 128  # 움직임 측정용 축소 크기


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def gray_frames(mp4):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-vf', f'fps={FPS},scale={GW}:{GH},format=gray',
                        '-f', 'rawvideo', '-'], capture_output=True)
    a = np.frombuffer(r.stdout, np.uint8)
    return a[: len(a) // (GW * GH) * GW * GH].reshape(-1, GH, GW).astype(np.int16)


def full_frames(mp4, step=1.0):
    """세로 배치 검사용: 1초마다 원래 크기 회색 프레임."""
    w, h = 270, 480
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-vf', f'fps={1/step},scale={w}:{h},format=gray',
                        '-f', 'rawvideo', '-'], capture_output=True)
    a = np.frombuffer(r.stdout, np.uint8)
    return a[: len(a) // (w * h) * w * h].reshape(-1, h, w)


def leading_silence(f, thr_db=-40):
    r = run(['ffmpeg', '-v', 'info', '-i', f, '-af', f'silencedetect=n={thr_db}dB:d=0.02', '-f', 'null', '-'])
    m = re.search(r'silence_start: (-?[\d.]+)\n.*?silence_end: ([\d.]+)', r.stderr, re.S)
    if m and float(m.group(1)) <= 0.01:
        return float(m.group(2))
    return 0.0


def main():
    mp4 = sys.argv[1]
    sheet = sys.argv[sys.argv.index('--sheet') + 1] if '--sheet' in sys.argv else os.path.splitext(mp4)[0] + '.subs.jpg'
    cues_p = os.path.splitext(mp4)[0] + '.cues.json'
    if not os.path.exists(cues_p):
        print(f'실패: {cues_p} 없음 — 최신 make_short.py로 다시 렌더해야 검사할 수 있다')
        sys.exit(1)
    c = json.load(open(cues_p))
    H = c['H']
    fails, warns, oks = [], [], []

    # ── 1) 세로 가운데 배치 ─────────────────────────────
    fr = full_frames(mp4)
    rows = (fr > 18).mean(axis=2) > 0.02  # 줄마다 검지 않은 칸이 2% 넘으면 내용 있음
    tops, bots = [], []
    for rw in rows:
        idx = np.where(rw)[0]
        if len(idx):
            tops.append(idx[0])
            bots.append(idx[-1])
    if tops:
        sc = H / fr.shape[1]
        top = np.percentile(tops, 10) * sc
        bot = H - np.percentile(bots, 90) * sc
        diff = abs(top - bot)
        msg = f'세로 배치: 위 여백 {top:.0f}px, 아래 여백 {bot:.0f}px, 차이 {diff:.0f}px'
        (fails if diff > H * 0.06 else oks).append(msg)

    # ── 2) 자막 ─────────────────────────────────────────
    subs = sorted(c['subs'], key=lambda s: s['a'])
    words = set(w.strip().lower() for w in open('/usr/share/dict/words'))
    for i, s in enumerate(subs):
        d = s['b'] - s['a']
        txt = s['text']
        if s['b'] > c['total'] + 0.05:
            fails.append(f"자막이 영상 끝을 넘음: '{txt}' ({s['b']:.1f}s > {c['total']:.1f}s)")
        if d < 0.6:
            warns.append(f"자막 너무 짧음 {d:.2f}s: '{txt}'")
        if len(txt) / max(d, 0.01) > 26:
            warns.append(f"자막 읽기 빠름 {len(txt) / d:.0f}자/초: '{txt}'")
        for t in subs[i + 1:]:
            if t['a'] >= s['b'] - 0.05:
                break
            if abs(t['y'] - s['y']) < 110:
                fails.append(f"자막 두 개가 같은 자리에 겹침: '{txt}' / '{t['text']}' @{t['a']:.1f}s")
        if re.search(r'\b(the|a|an|of|to|and)\s*$', txt, re.I):
            warns.append(f"자막이 관사·접속사로 끝남(줄 나누기 이상): '{txt}'")
        if re.search(r'[A-Za-z]{3}', txt):
            odd = [w for w in re.findall(r"[A-Za-z']+", txt)
                   if len(w) > 3 and w.lower().strip("'") not in words and not w[0].isupper()
                   and not re.sub(r"('s|s|ed|ing|'re|'ll|n't|'ve|'d|es|ly|est|er)$", '', w.lower()) in words]
            if odd:
                warns.append(f"사전에 없는 단어 {odd}: '{txt}' (오타인지 확인)")
    if subs:
        # 자막마다 가운데 순간을 한 장씩 모아 둔다(Claude가 Read로 보고 위치·가림·번역을 확인)
        sel = '+'.join(f"between(t,{(s['a'] + s['b']) / 2:.2f},{(s['a'] + s['b']) / 2 + 0.09:.2f})" for s in subs[:40])
        n = min(len(subs), 40)
        run(['ffmpeg', '-y', '-v', 'error', '-i', mp4, '-vf',
             f"select='{sel}',scale=216:384,tile=8x{(n + 7) // 8}", '-frames:v', '1', '-vsync', 'vfr', sheet])
        oks.append(f'자막 {len(subs)}개, 장면 모음: {sheet}')

    # ── 3) 효과음 ───────────────────────────────────────
    g = gray_frames(mp4)
    motion = np.r_[0, np.abs(np.diff(g, axis=0)).mean(axis=(1, 2))]
    base = np.median(motion) + 1e-6
    cuts = c.get('cuts', []) + c.get('rank_starts', [])
    starts = [s['a'] for s in subs] + [n_['t'] for n_ in c['narr']]
    prev = None
    used = {}
    for s in sorted(c['sfx'], key=lambda x: x['t']):
        t, name = s['t'], s['name']
        lead = leading_silence(s['file'])
        if lead > 0.06:
            fails.append(f'효과음 {name} @{t:.1f}s: 파일 앞 무음 {lead:.2f}s → 소리가 늦게 들림. 앞 무음 잘라라')
        if c['genre'] in ('kp', 'dr') and t < 0.8:
            fails.append(f'효과음 {name} @{t:.1f}s: 원본 소리로 시작하는 장르는 첫 0.8초 효과음 금지')
        i0, i1 = max(0, int((t - 0.35) * FPS)), int((t + 0.35) * FPS) + 1
        peak = motion[i0:i1].max() / base if i1 > i0 and i0 < len(motion) else 0
        near_cut = any(abs(t - x) <= 0.35 for x in cuts)
        near_word = any(abs(t - x) <= 0.3 for x in starts)
        why = []
        if peak >= 1.8:
            why.append(f'화면 움직임 {peak:.1f}배')
        if near_cut:
            why.append('컷')
        if near_word:
            why.append('자막/내레이션 시작')
        if not why:
            fails.append(f'효과음 {name} @{t:.1f}s: 근처에 화면 사건·컷·말 시작이 없음(뜬금없음)')
        else:
            oks.append(f"효과음 {name} @{t:.1f}s: 근거 {', '.join(why)}")
        for nr in c['narr']:
            if nr['t'] + 0.3 < t < nr['t'] + nr['d'] - 0.3:
                warns.append(f'효과음 {name} @{t:.1f}s: 내레이션 문장 한가운데를 덮음')
                break
        if prev is not None and t - prev < 1.2:
            warns.append(f'효과음 {name} @{t:.1f}s: 앞 효과음과 {t - prev:.1f}초 간격(너무 촘촘)')
        stem = re.sub(r'_\d+$', '', name)
        used[stem] = used.get(stem, 0) + 1
        prev = t
    # jc-remotion-skills remotion-sfx 4.4 감사 기준(사용자 피드백으로 정해진 숫자)
    n_sfx = len(c['sfx'])
    for stem, k in used.items():
        if n_sfx >= 4 and k / n_sfx > 0.35:
            warns.append(f'효과음 {stem}이 전체의 {k / n_sfx:.0%} (한 종류 35% 넘으면 연사처럼 들림)')
    ts = sorted(c['sfx'], key=lambda x: x['t'])
    for i, s in enumerate(ts):
        stem = re.sub(r'_\d+$', '', s['name'])
        same = [x for x in ts[i:] if re.sub(r'_\d+$', '', x['name']) == stem and x['t'] - s['t'] <= 30]
        if len(same) > 2:
            fails.append(f'효과음 {stem}을 30초 안에 {len(same)}번 씀(국소 반복)')
            break
    if n_sfx and c['total'] / n_sfx < 2.5:
        fails.append(f"효과음 밀도 {c['total'] / n_sfx:.1f}초에 1개 (2.5초보다 촘촘하면 시끄러움)")
    per10 = len(c['sfx']) / max(c['total'], 1) * 10
    oks.append(f"효과음 {len(c['sfx'])}개(10초당 {per10:.1f}개)")

    print(f'# 검사: {os.path.basename(mp4)} ({c["total"]:.1f}초)')
    for k, lst in (('실패', fails), ('경고', warns), ('통과', oks)):
        for m in lst:
            print(f'- {k}: {m}')
    print(f'\n결과: {"실패" if fails else "통과"} (실패 {len(fails)}, 경고 {len(warns)})')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
