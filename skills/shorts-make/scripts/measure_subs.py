#!/usr/bin/env python3
"""가무리형 자막을 프레임(30fps)마다 색 마스크로 재서 등장·퇴장·위치·크기·움직임을 뽑는다.
참고 영상과 우리가 만든 영상에 똑같이 돌려 두 결과를 비교한다(compare_subs 참고).
사용: measure_subs.py video.mp4 --out subs.json [--y0 560]
- 노랑 대사(#f6fa28 근처), 청록 이름표(#3ee6d0), 분홍 해설(#ec4e6e)을 따로 잡아 덩어리(run)로 묶는다.
- run: {kind,f0,f1,t0,t1,bbox0,bbox1,frames:[[f,x0,y0,x1,y1,n],..]} (bbox=x0,y0,x1,y1)
"""
import sys, json, argparse, subprocess
import numpy as np, cv2
W, H, FPS = 1080, 1920, 30


def frames(path):
    p = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-i', path, '-vf', f'fps={FPS},scale={W}:{H}',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)


MASKS = {
    'yellow': lambda r, g, b: (r > 200) & (g > 235) & (b < 45),
    'cyan': lambda r, g, b: (r < 70) & (g > 230) & (b > 220),
    'pink': lambda r, g, b: (r > 230) & (g < 110) & (b > 60) & (b < 150),
}


def bbox(m, y0, minn=40):
    """가장 픽셀이 많은 덩어리 하나의 범위(장면 속 같은 색 잡음 제거)"""
    m = m.copy(); m[:y0] = False
    if int(m.sum()) < minn:
        return None
    mu = m.astype(np.uint8)
    d = cv2.dilate(mu, np.ones((19, 61), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(d)
    best, bn = None, 0
    for k in range(1, n):
        c = int((mu[lab == k]).sum())
        if c > bn:
            best, bn = k, c
    if bn < minn:
        return None
    ys, xs = np.where((lab == best) & (mu > 0))
    return [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()), bn]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video'); ap.add_argument('--out', required=True); ap.add_argument('--y0', type=int, default=560)
    a = ap.parse_args()
    rec = {k: [] for k in MASKS}
    nf = 0
    for i, fr in enumerate(frames(a.video)):
        nf = i + 1
        r, g, b = (fr[:, :, c].astype(np.int16) for c in range(3))
        for k, fn in MASKS.items():
            bb = bbox(fn(r, g, b), a.y0, 25 if k == 'cyan' else 40)
            rec[k].append(bb)
    runs = []
    for k, lst in rec.items():
        cur = None
        for i, bb in enumerate(lst + [None]):
            if bb and cur and i - cur['f1'] <= 2 and abs(bb[1] - cur['frames'][-1][2]) < 220:
                cur['f1'] = i; cur['frames'].append([i] + bb)
            else:
                if cur and len(cur['frames']) >= 3:
                    cur['t0'] = round(cur['f0'] / FPS, 3); cur['t1'] = round((cur['f1'] + 1) / FPS, 3)
                    runs.append(cur)
                cur = {'kind': k, 'f0': i, 'f1': i, 'frames': [[i] + bb]} if bb else None
    runs.sort(key=lambda r: (r['f0'], r['kind']))
    json.dump({'frames': nf, 'runs': runs}, open(a.out, 'w'), ensure_ascii=False)
    for r in runs:
        f = r['frames']
        print(f"{r['kind']:6s} {r['t0']:6.2f}-{r['t1']:6.2f}  first={f[0][1:5]} last={f[-1][1:5]} n0={f[0][5]} nmax={max(q[5] for q in f)}")


if __name__ == '__main__':
    main()


def segments(path_json):
    """프레임 목록을 '같은 자막' 단위로 쪼갠다. 글자 크기(폭·높이)와 픽셀 수가 거의 같고 프레임당 이동이 40px 안이면 한 자막이다
    (미끄러져 들어오는 움직이는 자막도 하나로 묶고 path에 프레임별 좌상단을 남긴다).
    반환: [{kind,f0,f1,t0,t1,bbox(첫 프레임),n,move,path:[[f,x0,y0],..] (move>6일 때)}]"""
    d = json.load(open(path_json))
    out = []
    for r in d['runs']:
        cur = None
        for q in r['frames']:
            f, x0, y0, x1, y1, n = q
            if cur:
                l = cur['all'][-1]
                same = f - cur['f1'] <= 2 and abs((x1 - x0) - (l[3] - l[1])) < 10 and abs((y1 - y0) - (l[4] - l[2])) < 10 \
                    and abs(n - l[5]) < 0.15 * l[5] and abs(x0 - l[1]) < 40 and abs(y0 - l[2]) < 40
            if cur and same:
                cur['f1'] = f; cur['all'].append(q)
            else:
                if cur: out.append(cur)
                cur = {'kind': r['kind'], 'f0': f, 'f1': f, 'all': [q]}
        if cur: out.append(cur)
    res = []
    for s in out:
        if s['f1'] - s['f0'] < 2:
            continue
        a = s['all']
        mv = max(abs(q[1] - a[0][1]) + abs(q[2] - a[0][2]) for q in a)
        e = {'kind': s['kind'], 'f0': s['f0'], 'f1': s['f1'], 't0': round(s['f0'] / FPS, 3),
             't1': round((s['f1'] + 1) / FPS, 3), 'bbox': a[0][1:5], 'n': a[0][5], 'move': mv}
        if mv > 6:
            e['path'] = [[q[0], q[1], q[2]] for q in a]
        res.append(e)
    return sorted(res, key=lambda z: (z['f0'], z['kind']))
