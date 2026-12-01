"""자막마다 글꼴 굵기·크기·테두리 두께·위치를 참고 프레임과 맞대어 고르고(눈대중 금지),
고른 자막 그림으로 참고 영상에서 프레임마다 위치를 다시 찾아 등장·퇴장 프레임과 움직임 경로를 정한다.
사용: python3 fit_texts.py <sources/ID.json> <참고.mp4> <바탕.mov> [id,id...]
- 바탕.mov: build_copy가 만든 글자 없는 원본 배치(참고와 같은 시간축).
- 후보 자막을 바탕 위에 얹은 그림과 참고 프레임의 차이(편집자 글자 자리 ∪ 후보 글자 자리)가 가장 작은 값을 고른다.
- 박스 자막은 검정 사각형을 픽셀로 재서 박스 크기를 정한다.
- 결과: texts[].fit{size,sw,font,box,pad,err,...}, texts[].x/y/t0/t1/path/hidden 을 고쳐 쓴다.
"""
import sys, json, subprocess, itertools, os
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(__file__))
from text_styles import render_p, STYLE

W, H, FPS = 1080, 1920, 30
FAM = {'box': ['medium', 'semibold', 'bold'], 'stroke': ['semibold', 'bold', 'xbold', 'black'],
       'yellowhand': ['yeonsung'], 'pinkhand': ['yeonsung'], 'boxhand': ['yeonsung'],
       'pinkglow': ['medium', 'semibold', 'yeonsung'], 'starpink': ['semibold', 'yeonsung']}


def frames(path, i0, n):
    b = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{max(0, i0) / FPS + 0.001:.3f}', '-i', path,
                        '-frames:v', str(n), '-vf', f'scale={W}:{H}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                       capture_output=True).stdout
    k = len(b) // (W * H * 3)
    return [np.frombuffer(b[j * W * H * 3:(j + 1) * W * H * 3], np.uint8).reshape(H, W, 3).astype(np.float32) for j in range(k)]


def comp(Bc, a, ox, oy):
    out = Bc.copy()
    h, w = a.shape[:2]
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(Bc.shape[1], ox + w), min(Bc.shape[0], oy + h)
    if x1 <= x0 or y1 <= y0:
        return out, None
    s = a[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    al = s[..., 3:] / 255
    out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - al) + s[..., :3] * al
    m = np.zeros(Bc.shape[:2], bool)
    m[y0:y1, x0:x1] = s[..., 3] > 20
    return out, m


def err(Bc, Rc, MASK, a, ox, oy):
    out, m = comp(Bc, a, ox, oy)
    u = MASK if m is None else (m | MASK)
    return float(np.abs(out - Rc)[u].mean()) if u.any() else 1e9


def locate(Rc, a):
    """자막 그림(불투명한 부분)을 참고 영역에서 가장 잘 맞는 자리"""
    rgb = np.ascontiguousarray(a[..., :3])
    mk = (a[..., 3:] > 200).astype(np.float32).repeat(3, 2)
    if rgb.shape[0] > Rc.shape[0] or rgb.shape[1] > Rc.shape[1] or mk.sum() < 30:
        return None, 1e9
    r = cv2.matchTemplate(Rc, rgb, cv2.TM_SQDIFF, mask=mk)
    r[~np.isfinite(r)] = 1e18
    v, _, loc, _ = cv2.minMaxLoc(r)
    return loc, float(np.sqrt(max(v, 0) / mk.sum()))


def rms_at(F, a, x, y):
    """프레임 F에서 (x,y)에 놓은 자막 그림의 화면 안 부분만으로 잰 차이"""
    h, w = a.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 - x0 < 10 or y1 - y0 < 10:
        return 1e9, 0
    s = a[y0 - y:y1 - y, x0 - x:x1 - x]
    m = s[..., 3] > 200
    if m.sum() < 30:
        return 1e9, 0
    return float(np.sqrt(((F[y0:y1, x0:x1] - s[..., :3]) ** 2)[m].mean())), m.sum() / max(1, (a[..., 3] > 200).sum())


def fit_one(t, ref, base):
    f0, f1 = int(round(t['t0'] * FPS)), int(round(t['t1'] * FPS))
    hid = {int(round(q * FPS)) for q in t.get('hidden', [])}
    path = {int(round(q[0] * FPS)): (q[1], q[2]) for q in t.get('path', [])}
    cand = [k for k in range(f0, f1) if k not in hid]
    if path:  # 움직이는 자막은 가장 덜 움직이는 프레임에서 맞춘다(번짐 적음)
        sp_ = lambda k: (abs(path.get(k + 1, path.get(k, (0, 0)))[0] - path.get(k - 1, path.get(k, (0, 0)))[0]) +
                         abs(path.get(k + 1, path.get(k, (0, 0)))[1] - path.get(k - 1, path.get(k, (0, 0)))[1]))
        cand = [k for k in cand if k in path] or cand
        i = min(cand, key=lambda k: (sp_(k), abs(k - (f0 + f1) / 2)))
    else:
        i = min(cand, key=lambda k: abs(k - (f0 + f1) / 2))
    ax, ay = path.get(i, (t['x'], t['y'])) if path else (t['x'], t['y'])
    R, B = frames(ref, i, 1)[0], frames(base, i, 1)[0]
    m = 110 if path else 50
    X0, Y0 = max(0, int(ax) - m), max(0, int(ay) - m)
    X1, Y1 = min(W, int(ax) + t['w'] + m), min(H, int(ay) + t['h'] + m)
    Rc, Bc = R[Y0:Y1, X0:X1], B[Y0:Y1, X0:X1]
    MASK = cv2.dilate((np.abs(Rc - Bc).max(2) > 60).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    st = STYLE[t['style']]
    best = None
    if st.get('box'):
        blk = (Rc.max(2) < 28).astype(np.uint8)
        n, lab, sts, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(blk, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)))
        sc = [(abs(sts[k, 2] - t['w']) + abs(sts[k, 3] - t['h']), k) for k in range(1, n)
              if sts[k, 4] > 0.5 * t['w'] * t['h'] and sts[k, 2] < 1.3 * t['w'] + 20 and sts[k, 3] < 1.3 * t['h'] + 20]
        if not sc:
            sc = [(0, 1 + int(np.argmax(sts[1:, 4])))]
        k = min(sc)[1]
        bx, by, bw, bh = (int(v) for v in sts[k, :4])
        box = (bw, bh)
        for font in FAM[t['style']]:
            for size in range(int(bh * 0.45), int(bh * 0.95), 2):
                a = np.asarray(render_p(t['text'], t['style'], size, 0, font, t.get('color'), box), np.float32)
                e = err(Bc, Rc, MASK, a, bx, by)
                if not best or e < best[0]:
                    best = (e, dict(size=size, sw=0, font=font, box=list(box), pad=[0, 0]), (bx, by))
        p = best[1]
        for px, py in itertools.product(range(-10, 11, 2), range(-10, 11, 2)):
            for ds in (-2, 0, 2):
                a = np.asarray(render_p(t['text'], t['style'], p['size'] + ds, 0, p['font'], t.get('color'), box, (px, py)), np.float32)
                e = err(Bc, Rc, MASK, a, bx, by)
                if e < best[0]:
                    best = (e, dict(p, size=p['size'] + ds, pad=[px, py]), (bx, by))
    else:
        hh = t['h']
        for font in FAM[t['style']]:
            for swr in (0.03, 0.05, 0.07, 0.09, 0.11, 0.13):
                for size in range(int(hh * 0.7), int(hh * 1.4), 3):
                    sw = max(1, int(round(swr * size)))
                    a = np.asarray(render_p(t['text'], t['style'], size, sw, font, t.get('color')), np.float32)
                    loc, _ = locate(Rc, a)
                    if loc is None:
                        continue
                    e = err(Bc, Rc, MASK, a, loc[0], loc[1])
                    if not best or e < best[0]:
                        best = (e, dict(size=size, sw=sw, font=font), loc)
        p = best[1]
        for ds in (-1, 1, -2, 2):
            a = np.asarray(render_p(t['text'], t['style'], p['size'] + ds, p['sw'], p['font'], t.get('color')), np.float32)
            loc, _ = locate(Rc, a)
            if loc is not None:
                e = err(Bc, Rc, MASK, a, loc[0], loc[1])
                if e < best[0]:
                    best = (e, dict(p, size=p['size'] + ds), loc)
    base_err = float(np.abs(Bc - Rc)[MASK].mean()) if MASK.any() else 0
    e, p, loc = best
    t['fit'] = dict(p, err=round(e, 2), err_none=round(base_err, 2), frame=i)
    return i, (X0 + loc[0], Y0 + loc[1])


def place(t, i, xy):
    """맞춘 자리로 옮긴다. 움직이는 자막은 track_texts 경로(시각·숨김 그대로)를 맞춘 프레임 기준 차이만큼 통째로 민다."""
    path = {int(round(q[0] * FPS)): q for q in t.get('path', [])}
    if path and i in path:
        ox, oy = xy[0] - path[i][1], xy[1] - path[i][2]
        t['path'] = [[q[0], q[1] + ox, q[2] + oy] for q in t['path']]
        t['x'] += ox; t['y'] += oy
    else:
        t['x'], t['y'] = int(xy[0]), int(xy[1])
    t['fit']['dx'] = t['fit']['dy'] = 0


def track(t, ref, i, xy):
    """맞춘 자막 그림으로 프레임마다 자리를 다시 찾는다."""
    p = t['fit']
    a = np.asarray(render_p(t['text'], t['style'], p['size'], p['sw'], p['font'], t.get('color'),
                            tuple(p['box']) if p.get('box') else None, tuple(p.get('pad') or (0, 0))), np.float32)
    h, w = a.shape[:2]
    f0, f1 = int(round(t['t0'] * FPS)), int(round(t['t1'] * FPS))
    s0 = max(0, min(f0, i) - 15)
    F = frames(ref, s0, max(f1, i) + 15 - s0)
    r0, _ = rms_at(F[i - s0], a, *xy)
    thr = max(35.0, r0 * 1.7)
    pos = {i: xy}
    moving = bool(t.get('path'))
    for step in (1, -1):
        k, (x, y), v, miss = i + step, xy, (0, 0), 0
        while 0 <= k - s0 < len(F) and miss <= 2:
            px, py = x + v[0], y + v[1]
            r = 90 if moving else 12
            X0, Y0 = max(0, px - r), max(0, py - r)
            X1, Y1 = min(W, px + w + r), min(H, py + h + r)
            best = None
            if X1 - X0 >= w and Y1 - Y0 >= h:
                loc, _ = locate(F[k - s0][Y0:Y1, X0:X1], a)
                if loc is not None:
                    cx, cy = X0 + loc[0], Y0 + loc[1]
                    best = (rms_at(F[k - s0], a, cx, cy)[0], cx, cy)
            if moving and (best is None or best[0] > thr):  # 화면 가장자리로 나가는 중: 예측 자리 주변만
                for dx, dy in itertools.product(range(-12, 13, 3), range(-12, 13, 3)):
                    rr, frac = rms_at(F[k - s0], a, px + dx, py + dy)
                    if frac > 0.15 and (best is None or rr < best[0]):
                        best = (rr, px + dx, py + dy)
            if best and best[0] <= thr:
                nx, ny = best[1], best[2]
                v = (nx - x, ny - y) if moving else (0, 0)
                x, y = nx, ny
                pos[k] = (int(x), int(y)); miss = 0
            else:
                miss += 1
            k += step
    ks = sorted(pos)
    xs = [pos[k][0] for k in ks]; ys = [pos[k][1] for k in ks]
    t['t0'], t['t1'] = round(ks[0] / FPS, 3), round((ks[-1] + 1) / FPS, 3)
    t['x'], t['y'] = int(np.median(xs)), int(np.median(ys))
    if max(xs) - min(xs) > 3 or max(ys) - min(ys) > 3:
        t['path'] = [[round(k / FPS, 3), pos[k][0], pos[k][1]] for k in ks]
    else:
        t.pop('path', None)
    t['hidden'] = [round(k / FPS, 3) for k in range(ks[0], ks[-1] + 1) if k not in pos]
    t['fit']['dx'] = t['fit']['dy'] = 0
    t['fit']['thr'] = round(thr, 1)


def main():
    jp, ref, base = sys.argv[1:4]
    only = sys.argv[4].split(',') if len(sys.argv) > 4 else None
    d = json.load(open(jp))
    for t in d['texts']:
        if only and t['id'] not in only:
            continue
        i, xy = fit_one(t, ref, base)
        place(t, i, xy)
        print(t['id'], t['text'], t['t0'], t['t1'], t['x'], t['y'], 'path' if t.get('path') else '-', t['fit'], flush=True)
        json.dump(d, open(jp, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
