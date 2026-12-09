#!/usr/bin/env python3
"""얹은 글자 상자(순위 목록·말풍선·스티커·제목 띠·자막)가 사람·동물 머리를 덮는지 본다(12/09 판정 3편 탈락: 요즘 뭐봄 구조 TOP5 순위 목록이 고양이 귀, btsgame4 순위 목록이 팬·애쉬턴 얼굴, 아기 편 '4.輪っか' 줄이 아기 이마).
sub_face.py는 정면 얼굴(haar)만 봐서 동물·아기·옆얼굴을 못 잡았다. 머리 자리는 두 가지로 찾는다.
- macOS Vision(vision_heads.py): 사람 얼굴 상자+이마, 사람 자세 점(코·눈·귀), 고양이·개 자세 점(귀·눈·코).
- YOLOv8n(people_frame.py와 같은 모델): Vision이 못 보는 동물(새·말·소·곰 등)은 상자 위 45%, 고양이·개 상자 안에 Vision 머리가 없으면 상자 위 35%를 머리로 본다.
  사람 상자 위쪽은 머리로 치지 않는다(12/09 시험: 판정 통과 6편 중 5편이 가슴·배경까지 걸림). 사람은 Vision 얼굴·자세 점만 쓴다.
글자 상자 좌표·시간은 make_short.py가 <완성>.cues.json 'overlays'에 남긴다(자막은 'subs' 'boxes').
본 자막 줄(설명 narr·narry, 대사 line, 검정 박스)은 sub_face.py가 따로 본다 → 여기선 말풍선·속마음·소리 같은 작은 글만 본다(동물 몸 위 자막을 머리로 세는 헛잡힘을 줄임).
overlays 기록이 없는 예전 렌더는 편 JSON으로 순위 목록 자리(rank_small_y·구간 rank_x·rank_y)를 다시 그려 본다.
  python3 cover_face.py check 완성.mp4            → COVER PASS | COVER FAIL (어느 글이 몇 초에 누구 머리를 덮나)
  python3 cover_face.py check 완성.mp4 --legacy   → overlays 기록이 있어도 편 JSON으로 순위 목록을 다시 그려 본다(확인용)
겹침: 한 프레임에서 글 줄 상자와 머리 자리 겹친 넓이가 머리 넓이의 FRAC 이상이거나 한 줄 넓이의 LINE_FRAC 이상이면 그 프레임은 덮음. 덮은 프레임이 2장(0.5초 간격) 이상이면 실패."""
import json, os, subprocess, sys, tempfile

D = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.expanduser('~/programming/vibecoding/쇼츠')
MODEL = os.path.expanduser('~/.cache/yolo/yolov8n.pt')
FPS = 2            # 0.5초마다 한 장
ANIMALS = set(range(14, 24))   # COCO bird cat dog horse sheep cow elephant bear zebra giraffe
CONF = 0.35
MIN_HEAD = 60      # 머리 자리 한 변이 이보다 작으면(먼 관중) 뺀다
FRAC = 0.06        # 머리 넓이의 6% 이상 덮으면
LINE_FRAC = 0.25   # 또는 글 한 줄 넓이의 25% 이상이 머리 위에 있으면
MIN_FRAMES = 2
HALF = 55          # 자막 한 줄 반 높이(sub_face.py와 같다)
MAIN_SUBS = {None, 'narr', 'narry', 'line'}   # 본 자막 줄 — sub_face.py 몫
_m = None


def model():
    global _m
    if _m is None:
        from ultralytics import YOLO
        _m = YOLO(MODEL if os.path.exists(MODEL) else 'yolov8n.pt')
    return _m


def yolo_heads(img, vis):
    """Vision이 못 보는 동물 머리. vis: 같은 그림의 Vision 머리들."""
    r = model()(img, classes=sorted(ANIMALS), conf=CONF, verbose=False)[0]
    out = []
    for (bx, c, k) in zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist()):
        x0, y0, x1, y1 = bx
        c = int(c)
        if c in (15, 16):   # 고양이·개: Vision 자세 점 머리가 상자 안에 있으면 그것을 쓴다
            if any(inter(v, bx) > 0.5 * (v[2] - v[0]) * (v[3] - v[1]) for v in vis if v[4] == 'apose'):
                continue
            hy = y0 + 0.35 * (y1 - y0)
        else:
            hy = y0 + 0.45 * (y1 - y0)
        if x1 - x0 >= MIN_HEAD and hy - y0 >= MIN_HEAD:
            out.append([round(x0), round(y0), round(x1), round(hy), 'yolo' + str(c), round(k, 2)])
    return out


def heads_all(paths):
    """그림들(1080x1920 완성 화면) → {경로: [[x0,y0,x1,y1,종류,신뢰도],..]}."""
    vis = {}
    for i in range(0, len(paths), 60):
        o = subprocess.run(['uv', 'run', '-q', '--no-project', '--with', 'pyobjc-framework-Vision', '--with', 'pyobjc-framework-Quartz',
                            'python', D + '/vision_heads.py', *paths[i:i + 60]], capture_output=True, text=True)
        if o.returncode:
            raise SystemExit('COVER FAIL Vision 실행 실패: ' + o.stderr[-200:])
        vis.update(json.loads(o.stdout))
    out = {}
    for p in paths:
        v = [h for h in vis.get(p, []) if h[2] - h[0] >= 30 and h[3] - h[1] >= 30]
        out[p] = v + yolo_heads(p, v)
    return out


def inter(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def covers(boxes, hd):
    """글 줄 상자들이 머리 자리 하나를 덮나 → 겹친 넓이(덮음 기준 미달이면 0).
    머리 넓이의 FRAC 이상이거나, 글 한 줄 넓이의 LINE_FRAC 이상이 머리 위에 있으면 덮음(큰 얼굴 귀·이마에 한 줄이 걸린 경우)."""
    s = sum(inter(b, hd) for b in boxes)
    area = (hd[2] - hd[0]) * (hd[3] - hd[1])
    line = any(inter(b, hd) >= LINE_FRAC * (b[2] - b[0]) * (b[3] - b[1]) for b in boxes)
    return s if s and (s >= FRAC * area or line) else 0


def cover_hits(items, frames):
    """items: [{'kind','text','a','b','boxes':[[x0,y0,x1,y1],..]}], frames: [(t, [머리..])].
    → [(item, [(t, 머리, 넓이)..])] 덮은 프레임이 MIN_FRAMES 이상인 것(글이 그 프레임 수보다 짧게 뜨면 1장이어도)."""
    bad = []
    for it in items:
        fr = [(t, hs) for t, hs in frames if it['a'] - 1e-3 <= t <= it['b'] + 1e-3]
        hit = []
        for t, hs in fr:
            for hd in hs:
                s = covers(it['boxes'], hd)
                if s:
                    hit.append((t, hd, s)); break
        if hit and len(hit) >= min(MIN_FRAMES, max(1, len(fr))):
            bad.append((it, hit))
    return bad


def ink_boxes(png, ox, oy, thr=100, gap=3):
    """얹은 그림의 글 줄 상자들(불투명한 줄 묶음마다 가로 범위) — 완성 화면 좌표."""
    from PIL import Image
    import numpy as np
    a = np.asarray(Image.open(png).convert('RGBA'))[:, :, 3] > thr
    rows = np.where(a.any(1))[0]
    out = []
    if not len(rows):
        return out
    runs, s, p = [], rows[0], rows[0]
    for r in rows[1:]:
        if r - p > gap:
            runs.append((s, p)); s = r
        p = r
    runs.append((s, p))
    for s, e in runs:
        cols = np.where(a[s:e + 1].any(0))[0]
        out.append([int(ox + cols[0]), int(oy + s), int(ox + cols[-1] + 1), int(oy + e + 1)])
    return out


def sub_items(c):
    """cues subs → 검사 항목. 원본 이름표 다시 쓰기(animlabel)는 자리를 못 옮겨 뺀다(sub_face.py와 같다)."""
    W = c.get('W', 1080)
    out = []
    for s in c.get('subs', []):
        if s.get('style') == 'animlabel' or s.get('style') in MAIN_SUBS:
            continue
        if s.get('boxes'):
            bx = s['boxes']
        else:
            cy = s['y'] if s.get('style') else s['y'] + 130
            if s.get('w') and s.get('x') is not None:
                x0 = s['x'] if s.get('align') == 'left' else s['x'] - s['w'] / 2
                bx = [[x0, cy - HALF, x0 + s['w'], cy + HALF]]
            else:
                bx = [[0, cy - HALF, W, cy + HALF]]
        out.append({'kind': 'sub:' + str(s.get('style') or 'box'), 'text': s['text'], 'a': s['a'], 'b': s['b'], 'boxes': bx})
    return out


def legacy_overlays(c, ep):
    """overlays 기록이 없는 예전 렌더: 왼쪽 위 순위 목록을 편 JSON 값으로 다시 그려 자리를 얻는다.
    순위 칸 k = 순위가 있는 k번째 구간(make_short.py rank_spans와 같은 순서), 그 구간 rank_x·rank_y·rank_hide를 따른다."""
    sys.path.insert(0, REPO)
    import make_short as ms
    cfg = json.load(open(ep))
    if cfg.get('layout') != 'rankfull' or cfg.get('lv_bar') or not cfg.get('rank'):
        return []
    ms.HIDE_FIRST = bool(cfg.get('rank_hide_first'))
    rs, end = c.get('rank_starts') or [], (c.get('end_card') or [c['total']])[0]
    y = cfg.get('rank_small_y', c['top'] + 14)
    out = []
    with tempfile.TemporaryDirectory() as d:
        rsegs = [s for s in cfg['segments'] if s.get('rank')]
        for k, a in enumerate(rs):
            b = rs[k + 1] if k + 1 < len(rs) else end
            sg = rsegs[k] if k < len(rsegs) else {}
            if sg.get('rank_hide'):
                continue
            if k == 0 and cfg['segments'][0].get('rank'):
                a = 0.0
            p = f'{d}/r{k}.png'
            ms.rank_small_png(cfg['rank']['labels'], sg.get('rank', 0), p, cfg.get('rank_row', 74))
            ry = sg.get('rank_y') if sg.get('rank_y') is not None else y
            out.append({'kind': 'rank_list', 'text': f'순위 목록 #{sg.get("rank", "?")}', 'a': a, 'b': b - 0.001, 'boxes': ink_boxes(p, sg.get('rank_x', 0), ry)})
    return out


def frames_of(v, d):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', v, '-vf', f'fps={FPS}', '-q:v', '3', f'{d}/f%04d.jpg'], check=True)
    fs = sorted(os.listdir(d))
    return [((i + 0.5) / FPS, os.path.join(d, f)) for i, f in enumerate(fs)]   # fps 필터는 칸 가운데 시각


def scan(v, legacy=False, ep=None):
    p = v[:-4] + '.cues.json'
    if not os.path.exists(p):
        return None, None, []
    c = json.load(open(p))
    ep = ep or f'{REPO}/episodes/{os.path.basename(v)[:-4]}.json'
    if 'overlays' in c and not legacy:
        ov = c['overlays']
    elif os.path.exists(ep):   # 예전 렌더(overlays 없음): 순위 목록만 다시 그려 본다
        ov = legacy_overlays(c, ep)
    else:
        return c, None, []
    items = [o for o in ov if o.get('boxes')] + sub_items(c)
    with tempfile.TemporaryDirectory() as d:
        fr = frames_of(v, d)
        hs = heads_all([f for _, f in fr])
        top = c.get('top') or 0   # 제목 띠(영상 위 검은 바탕)는 영상이 아니다 → 머리 상자를 영상 칸으로 자른다
        frames = [(t, [[h[0], max(h[1], top), h[2], h[3], *h[4:]] for h in hs[f] if h[3] > top + 20]) for t, f in fr]
    return c, ov, cover_hits(items, frames)


def check(v, legacy=False, ep=None):
    c, ov, bad = scan(v, legacy, ep)
    if c is None:
        print('COVER SKIP cues.json 없음(make_short.py 편 아님)'); return 0
    if ov is None:
        print('COVER FAIL cues.json에 얹은 글자 상자(overlays) 기록도 편 JSON도 없음 → 지금 make_short.py로 다시 렌더'); return 1
    if 'overlays' not in c:
        print('  (overlays 기록 없는 예전 렌더 — 편 JSON으로 순위 목록 자리를 다시 그려 봄)')
    for it, hit in bad:
        t, hd, s = hit[0]
        print(f'  {it["a"]:.1f}~{it["b"]:.1f}s {it["kind"]} "{it["text"][:18]}" ← {hd[4]} 머리 {hd[:4]} {len(hit)}장(처음 {t:.1f}s, 겹침 {s}px²)')
    print(f'COVER FAIL 글 {len(bad)}개가 사람·동물 머리를 덮음 → 그 구간 rank_x·rank_y(목록은 접지 않는다)·말풍선 x·y를 옮기거나 원본을 다시 잘라 다시 렌더' if bad else 'COVER PASS')
    return 1 if bad else 0


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['check']:
        sys.exit(check(a[1], '--legacy' in a, a[a.index('--ep') + 1] if '--ep' in a else None))
    print(__doc__); sys.exit(2)
