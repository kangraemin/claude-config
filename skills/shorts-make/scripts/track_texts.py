"""참고 영상 위 편집자 글자(자막)를 프레임마다 따라가 실제 등장·퇴장 시각과 위치 경로를 잰다.
사용: python3 track_texts.py <참고.mp4> <바탕.mov> <seeds.json> <out.json>
- 바탕.mov: build_copy가 만든 글자 없는 원본 배치(참고와 같은 시간축). 편집자가 얹은 어두운 픽셀(박스·테두리)만 골라 글자 범위를 정한다.
- seeds.json: [{"id","t","x","y","w","h"}...]  t 시각에 글자가 대략 (x,y,w,h)에 보인다는 씨앗.
- 결과: 씨앗마다 {"id","t0","t1","x","y","w","h","path":[[t,x,y],...],"moves":bool}
  path는 1/30초마다 왼쪽 위 좌표. 움직임이 3px 안이면 moves=false(고정 자막).
"""
import sys, json, subprocess, numpy as np, cv2
FPS = 30; W, H = 1080, 1920; S = 2  # 반 해상도로 추적


def frames(path):
    p = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-i', path, '-vf', f'fps={FPS},scale={W}:{H}',
                          '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], stdout=subprocess.PIPE)
    out = []
    while True:
        b = p.stdout.read(W * H)
        if len(b) < W * H:
            break
        out.append(np.frombuffer(b, np.uint8).reshape(H, W))
    return out


def refine(A, B, g):
    """씨앗 근처에서 편집자가 더한 어두운 픽셀 덩어리로 글자 범위를 다시 잡는다"""
    x, y, w, h = g
    m = 80
    X0, Y0, X1, Y1 = max(0, x - m), max(0, y - m), min(W, x + w + m), min(H, y + h + m)
    a = A[Y0:Y1, X0:X1].astype(int); b = B[Y0:Y1, X0:X1].astype(int)
    dark = ((a < 50) & (b - a > 45)).astype(np.uint8)
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((21, 21), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(dark)
    best, bd = None, 1e9
    for k in range(1, n):
        cx, cy, cw, ch, ar = st[k]
        if ar < 0.3 * w * h or cw > 1.6 * w + 40 or ch > 2.2 * h + 30:
            continue
        d = abs(cx + cw / 2 - (x - X0 + w / 2)) + abs(cy + ch / 2 - (y - Y0 + h / 2))
        if d < bd:
            best, bd = (int(cx + X0), int(cy + Y0), int(cw), int(ch)), d
    return best or g


def main():
    ref, base, seeds_p, out_p = sys.argv[1:5]
    R = frames(ref); B = frames(base)
    n = min(len(R), len(B))
    Rs = [cv2.resize(f, (W // S, H // S), interpolation=cv2.INTER_AREA) for f in R[:n]]
    res = []
    for sd in json.load(open(seeds_p)):
        i0 = int(round(sd['t'] * FPS))
        g = (sd['x'], sd['y'], sd['w'], sd['h'])
        x, y, w, h = g if sd.get('noref') else refine(R[i0], B[i0], g)
        tx, ty, tw, th = x // S, y // S, max(8, w // S), max(8, h // S)
        tpl = Rs[i0][ty:ty + th, tx:tx + tw]
        pos = {i0: (x, y)}
        thr = sd.get('thr', 0.6)
        gap = sd.get('gap', 2)
        for step in (1, -1):
            px, py = tx, ty; i = i0 + step; miss = 0
            while 0 <= i < n and miss <= gap:
                r = 40
                X0, Y0 = max(0, px - r), max(0, py - r)
                win = Rs[i][Y0:min(H // S, py + th + r), X0:min(W // S, px + tw + r)]
                if win.shape[0] < th or win.shape[1] < tw:
                    break
                sc = cv2.matchTemplate(win, tpl, cv2.TM_CCOEFF_NORMED)
                _, mx, _, loc = cv2.minMaxLoc(sc)
                if mx >= thr:
                    px, py = X0 + loc[0], Y0 + loc[1]
                    pos[i] = (px * S, py * S); miss = 0
                else:
                    miss += 1
                i += step
        ks = sorted(pos)
        path = [[round(k / FPS, 3), pos[k][0], pos[k][1]] for k in ks]
        xs = [p[1] for p in path]; ys = [p[2] for p in path]
        moves = (max(xs) - min(xs) > 6) or (max(ys) - min(ys) > 6)
        res.append(dict(id=sd['id'], t0=round(ks[0] / FPS, 3), t1=round((ks[-1] + 1) / FPS, 3), x=x, y=y, w=w, h=h,
                        moves=moves, path=path if moves else [],
                        hidden=[round(k / FPS, 3) for k in range(ks[0], ks[-1] + 1) if k not in pos]))
        print(f"{sd['id']:>3} {res[-1]['t0']:6.2f}-{res[-1]['t1']:6.2f} x{x} y{y} w{w} h{h} {'움직임' if moves else '고정'}")
    json.dump(res, open(out_p, 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
