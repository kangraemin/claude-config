#!/usr/bin/env python3
"""참고 영상과 따라 만든 영상의 자막 측정(measure_subs.py 결과)을 비교한다.
사용: diff_subs.py ref.measure.json copy.measure.json   → 자막 단위로 등장·퇴장 시각 차(프레임), 위치 차(px), 크기 차
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from measure_subs import segments

a, b = segments(sys.argv[1]), segments(sys.argv[2])
used = set()
rows = []
for s in a:
    best, bo = None, 0
    for j, t in enumerate(b):
        if j in used or t['kind'] != s['kind']:
            continue
        o = min(s['t1'], t['t1']) - max(s['t0'], t['t0'])
        if o > bo:
            best, bo = j, o
    if best is None:
        rows.append((s, None)); continue
    used.add(best); rows.append((s, b[best]))
bad = 0
for s, t in rows:
    if t is None:
        print(f"{s['kind']:6s} {s['t0']:6.2f}-{s['t1']:6.2f} 참고에만 있음 bbox={s['bbox']}"); bad += 1; continue
    d0 = round((t['t0'] - s['t0']) * 30); d1 = round((t['t1'] - s['t1']) * 30)
    dx, dy = t['bbox'][0] - s['bbox'][0], t['bbox'][1] - s['bbox'][1]
    dw = (t['bbox'][2] - t['bbox'][0]) - (s['bbox'][2] - s['bbox'][0])
    flag = '' if abs(d0) <= 1 and abs(d1) <= 1 and abs(dx) <= 6 and abs(dy) <= 6 and abs(dw) <= 8 else '  <<'
    bad += bool(flag)
    print(f"{s['kind']:6s} {s['t0']:6.2f}-{s['t1']:6.2f} 등장 {d0:+d}f 퇴장 {d1:+d}f 위치 dx {dx:+d} dy {dy:+d} 폭 {dw:+d}{flag}")
for j, t in enumerate(b):
    if j not in used:
        print(f"{t['kind']:6s} {t['t0']:6.2f}-{t['t1']:6.2f} 우리에게만 있음 bbox={t['bbox']}"); bad += 1
print('차이 있는 자막', bad, '/', len(rows))
