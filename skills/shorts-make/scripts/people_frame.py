#!/usr/bin/env python3
"""가로 원본을 세로로 자를 때 컷마다 사람이 다 들어오게 잡는다(12/05 사용자 "세로에만 맞춰져서 양옆이 다 잘려 빙판만 보이는 게 너무 많다").
구간마다 프레임 5장에서 사람(YOLOv8n person)을 찾고, 모든 사람을 감싸는 가로 범위를 구한다.
- 그 범위가 세로 자르기 폭 안에 들어가면 cx만 사람 가운데로 옮긴다.
- 안 들어가면 'wide'(보여 줄 원본 폭 비율)를 적어 넓게 보여 주고 위아래는 같은 화면을 흐려 채운다(make_short.py bg blur).
편에 "view": 0.75를 적으면 모든 구간을 원본 폭 75% 이상으로 넓게 보여 준다(세로 꽉 채우기 대신).
구간에 "frame_lock": true가 있으면 건드리지 않는다.
  python3 people_frame.py episodes/x.json [--write]
출력: 구간마다 "i cx wide 사람수", RESULT: OK n개 고침 | FAIL
"""
import json, os, subprocess, sys, tempfile

W, H = 1080, 1920
MODEL = os.path.expanduser('~/.cache/yolo/yolov8n.pt')
_m = None


def model():
    global _m
    if _m is None:
        from ultralytics import YOLO
        _m = YOLO(MODEL if os.path.exists(MODEL) else 'yolov8n.pt')
    return _m


def probe(src):
    o = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                        '-of', 'csv=p=0', src], capture_output=True, text=True).stdout.strip().split(',')
    return int(o[0]), int(o[1])


def people(src, a, b, box, n=5):
    """[a,b] 구간 n장에서 사람 가로 범위(box 안 0~1)들을 돌려준다."""
    x0, y0, x1, y1 = box
    out = []
    with tempfile.TemporaryDirectory() as d:
        for k in range(n):
            t = a + (b - a) * (k + 0.5) / n
            f = os.path.join(d, f'{k}.jpg')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', src, '-frames:v', '1',
                            '-vf', f'crop=iw*{x1 - x0}:ih*{y1 - y0}:iw*{x0}:ih*{y0},scale=960:-2', f], check=True)
            r = model()(f, classes=[0], conf=0.35, verbose=False)[0]
            hh, ww = r.orig_shape
            for (bx0, by0, bx1, by1) in r.boxes.xyxy.tolist():
                if (by1 - by0) / hh >= 0.15:          # 아주 작은 뒤쪽 사람(관중·스태프 원경)은 뺀다
                    out.append((bx0 / ww, bx1 / ww))
    return out


def plan(cfg, seg, sw, sh):
    g = lambda k, d=None: seg.get(k, cfg.get(k, d))
    box = g('box') or [0, 0, 1, 1]
    top = cfg.get('top', 400 if cfg.get('layout') == 'rankfull' else 470) if cfg.get('title') else 0
    bw, bh = sw * (box[2] - box[0]), sh * (box[3] - box[1])
    Hc = H - top
    sc = max(W / bw, Hc / bh) * g('zoom', 1.0)
    keep = W / (bw * sc)                      # 세로 자르기가 보여 주는 원본 폭 비율
    view = cfg.get('view')                    # 편 전체를 원본 폭의 이 비율로 보여 준다(예 0.75, 12/05 사용자 "가로로 어느 정도 보여줘도 되잖아")
    P = people(g('source_path'), *seg['src'], box)
    if not P:
        return (0.5, view, 0) if view else (None, None, 0)
    lo, hi = min(p[0] for p in P), max(p[1] for p in P)
    lo, hi = max(0, lo - 0.03), min(1, hi + 0.03)
    need = hi - lo
    c = (lo + hi) / 2
    if view:
        need = max(need, view)
    if need <= keep and not view:
        cx = 0.5 if keep >= 1 else min(1, max(0, (c - keep / 2) / (1 - keep)))
        return round(cx, 3), None, len(P)
    wide = round(min(1.0, need), 3)
    cx = 0.5 if wide >= 1 else min(1, max(0, (c - wide / 2) / (1 - wide)))
    return round(cx, 3), wide, len(P)


def run(path, write=False):
    cfg = json.load(open(path))
    import req_checks as rq
    nm = os.path.basename(path).rsplit('.', 1)[0]
    if cfg.get('view') is None and (rq.is_dance(cfg, nm) or rq.is_idol(cfg, nm)):
        cfg['view'] = 1.0   # 12/10 40·51·52 "춤추는게 안보이면어떡해": 춤·아이돌 편은 기본으로 원본 폭 그대로(위아래 흐림 채움), 편 안에서 크기 하나
        print('춤·아이돌 편 → view 1.0(원본 폭 그대로)')
    if cfg.get('people_frame') == 'off':
        print('RESULT: OK 0 (people_frame off)'); return 0
    src = cfg.get('source')
    if not src or not cfg.get('segments'):
        print('RESULT: OK 0 (해당 형식 아님)'); return 0
    if not os.path.isabs(src):
        src = os.path.join(os.path.dirname(os.path.abspath(path)), '..', src)
    if not os.path.exists(src):
        print(f'RESULT: FAIL 원본 없음 {src}'); sys.exit(1)
    sw, sh = probe(src)
    if sw <= sh:
        print('RESULT: OK 0 (세로 원본)'); return 0
    changed = 0
    for i, s in enumerate(cfg['segments']):
        if s.get('frame_lock') or s.get('fit', cfg.get('fit')) == 'width' or 'src' not in s:
            continue
        cx, wide, n = plan({**cfg, 'source_path': src}, s, sw, sh)
        print(f'{i:2d} cx {cx} wide {wide} 사람 {n}')
        if cx is None:
            continue
        if s.get('cx') != cx or s.get('wide') != wide:
            changed += 1
        s['cx'] = cx
        if wide:
            s['wide'] = wide; s['bg'] = 'blur'
        else:
            s.pop('wide', None)
            if s.get('bg') == 'blur' and s.get('_pf_blur'):
                s.pop('bg')
        s['_pf_blur'] = bool(wide)
    if write and changed:
        json.dump(cfg, open(path, 'w'), ensure_ascii=False, indent=1)
    print(f'RESULT: OK {changed}개 고침')
    return changed


def ensure(path):
    """렌더러가 시작할 때 부른다. 가로 원본 세로 자르기 구간마다 사람이 다 들어오게 cx·wide를 적는다."""
    run(path, write=True)


if __name__ == '__main__':
    run(sys.argv[1], '--write' in sys.argv)
