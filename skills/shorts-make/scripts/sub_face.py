#!/usr/bin/env python3
"""자막이 얼굴을 가리는지 보고, 가리면 그 구간 자막 높이를 얼굴 밖으로 옮긴다(12/05 사용자 "자막위치가 진짜 너무 병신", 시험본 자막이 눈·코 위에 걸림).
make_short.py 편(<완성>.cues.json)만 본다. 자막이 뜨는 동안 프레임 4장에서 얼굴(눈썹~턱)을 찾는다.
  python3 sub_face.py check 완성.mp4            → FACE PASS | FACE FAIL (자막 몇 개가 얼굴 위)
  python3 sub_face.py fix 편.json 완성.mp4      → 가리는 구간에 line_y·sub_y를 적는다(아래 → 제목 띠 바로 밑 순서로 빈 곳). 다시 렌더한다.
얼굴 찾기는 OpenCV haar(opencv 5에는 없어 uv로 4.x를 불러 다시 실행한다)."""
import json, os, subprocess, sys, tempfile

try:
    import cv2
    cv2.CascadeClassifier
except (ImportError, AttributeError):
    os.execvp('uv', ['uv', 'run', '-q', '--no-project', '--python', '3.12', '--with', 'opencv-python-headless<5',
                     'python', os.path.abspath(__file__), *sys.argv[1:]])

SAFE_BOTTOM = 1480  # make_short.py와 같은 값(자막 아래 끝 상한)
UI_LINE = 1920 - 672  # gate.UI_BOTTOM: 쇼츠 아래 UI 자리 위끝. fix가 자막을 여기 아래로 옮기면 gate ui_zone이 막는다(12/10 bp-roast 1385~1435로 옮겨 실패)
HALF = 55           # 자막 한 줄 박스 반 높이
# 12/11 undercover 13.8·74초: Vision 자세 점 머리 상자가 y98~1920·y475~1920처럼 화면 높이 거의 전부로 잡혔다(프레임을 직접 보니 그 자리는 밴·거리 장면 전체이고 얼굴은 y700 아래).
# 쇼츠 세로 화면에서 얼굴(눈썹~턱) 한 개가 화면 높이 절반(960px)을 넘는 일은 없다 — 가장 큰 클로즈업(iu20·bp-roast 얼굴 클로즈업)도 600px 안팎. 그보다 큰 상자는 얼굴이 아니다.
FACE_MAX_H = 1920 // 2


def real_faces(fs):
    return [f for f in fs if f[3] - f[1] <= FACE_MAX_H]


def seg_rect_at(c, t):
    """make_short.py가 cues.json seg_rects에 적은 그 시각 구간의 선명한 영상 칸 [y0, 높이]. 없으면 None."""
    rs = c.get('seg_rects') or []
    if not rs:
        return None
    k = sum(1 for x in c.get('cuts', []) if t + 1e-3 >= x)
    return rs[min(k, len(rs) - 1)]


def in_video(fs, r, pad=20):
    """12/11 2x-dance 53.3초: Vision이 엎드린 사람 무더기를 얼굴 상자 (194,392)-(777,1200)으로 줬다. 영상 칸은 y 440부터라
    상자 위쪽 48px가 제목 띠(영상 없는 자리)에 걸쳐 있었다. 얼굴은 영상 칸 밖으로 나갈 수 없으니 칸 밖으로 pad 넘게 나간 상자는 뺀다."""
    if not r:
        return fs
    return [f for f in fs if f[1] >= r[0] - pad and f[3] <= r[0] + r[1] + pad]
CASC = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')


def gray_at(v, t):
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, 'f.jpg')
        subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', '-threads', '2', '-ss', f'{t:.3f}', '-i', v, '-frames:v', '1', f], check=True)
        return cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2GRAY)


YUNET = os.path.expanduser('~/.cache/yunet_2023mar.onnx')  # 12/10 haar(정면만)가 옆·아래 보는 얼굴을 놓쳐 자막이 얼굴을 다 가렸는데 FACE PASS → YuNet 먼저
YUNET_URL = 'https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx'


def yunet_faces(v, t, img=None):
    if not os.path.exists(YUNET):
        subprocess.run(['curl', '-sSL', '-o', YUNET, YUNET_URL])
    if not os.path.exists(YUNET) or os.path.getsize(YUNET) < 100000:
        return None
    if img is not None:
        im = cv2.imread(img)
    else:
      with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, 'f.jpg')
        subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', '-threads', '2', '-ss', f'{t:.3f}', '-i', v, '-frames:v', '1', f], check=True)
        im = cv2.imread(f)
    det = cv2.FaceDetectorYN.create(YUNET, '', (im.shape[1], im.shape[0]), 0.6, 0.3, 5000)
    _, r = det.detect(im)
    return [] if r is None else [(int(x), int(y + h * 0.12), int(x + w), int(y + h)) for x, y, w, h, *_ in r]


def faces(v, t, g=None):
    if g is None:
        y = yunet_faces(v, t)
        if y is not None:
            return y
    g = gray_at(v, t) if g is None else g
    # 얼굴 상자 위 15%는 이마라 자막이 걸려도 된다 → 눈썹~턱만 센다
    return [(x, y + int(h * 0.15), x + w, y + h) for x, y, w, h in CASC.detectMultiScale(g, 1.1, 6, minSize=(120, 120))]


def vision_heads(paths):
    """12/10 39·40 "자막이 얼굴을 다가리잖아": YuNet·haar는 정면·큰 얼굴 위주라 옆얼굴·고개 숙인 얼굴·무리 춤의 작은 얼굴을 놓쳤다.
    macOS Vision 얼굴(VNDetectFaceRectangles)과 사람 자세 점(VNDetectHumanBodyPose 눈·코)으로 만든 머리 상자를 더한다(vision_heads.py, 상주 일꾼 fastvision).
    작은 얼굴도 센다(가로 30px 이상). 얼굴 상자는 이마 30%를 붙여 돌려주므로 위 23%를 덜어 눈썹~턱만 남긴다."""
    if not paths or os.environ.get('SUB_FACE_VISION', '1') == '0':
        return {}
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import fastvision
        o = fastvision.run('vision_heads.py', paths, chunk=15, retries=0)
        if o.returncode:
            return {}
        raw = json.loads(o.stdout)
    except Exception:
        return {}
    out = {}
    for p, hs in raw.items():
        L = []
        for h in hs:
            x0, y0, x1, y1, kind = h[0], h[1], h[2], h[3], h[4]
            if kind not in ('face', 'hpose') or x1 - x0 < 30:
                continue
            if kind == 'face':
                y0 = y0 + (y1 - y0) * 0.23
            L.append((int(x0), int(y0), int(x1), int(y1)))
        out[p] = L
    return out


def center(s):
    return s['y'] if s.get('style') else s['y'] + 130  # 스타일 자막 y는 가운데, 검정 박스 자막 y는 png 위 끝


def hit(fs, cy, half=HALF, xr=None):
    # xr=(왼, 오른): 가로 범위를 아는 자막(make_short.py가 w를 적음)은 가로로도 겹친 얼굴만 센다(12/05 왼쪽 해설이 오른쪽 캠 얼굴 높이에 있다고 실패)
    return [f for f in fs if f[1] < cy + half and f[3] > cy - half and (xr is None or (f[0] < xr[1] and f[2] > xr[0]))]


def xrange_(s):
    if not s.get('w') or s.get('x') is None:
        return None
    return (s['x'], s['x'] + s['w']) if s.get('align') == 'left' else (s['x'] - s['w'] / 2, s['x'] + s['w'] / 2)


def cues_of(v):
    p = v[:-4] + '.cues.json'
    if not os.path.exists(p):
        return None
    return json.load(open(p))


def scan(v):
    c = cues_of(v)
    if not c:
        return None, []
    bad = []
    from concurrent.futures import ThreadPoolExecutor
    todo = [(i, s) for i, s in enumerate(c['subs']) if s.get('style') != 'animlabel']  # 원본 이름표를 같은 자리에 다시 쓴 것(12/05) — 자리를 옮기면 원본과 어긋난다
    tmp = tempfile.mkdtemp(prefix='subface_')
    def grab(job):
        i, s = job
        ts = [min(s['a'] + (s['b'] - s['a']) * (k + 0.5) / 4, s['b'] - 0.05) for k in range(4)]
        out = []
        for k, t in enumerate(ts):
            f = os.path.join(tmp, f'{i}_{k}.jpg')
            subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', '-threads', '2', '-ss', f'{t:.3f}', '-i', v, '-frames:v', '1', '-q:v', '3', f], check=True)
            out.append((t, f))
        return out
    with ThreadPoolExecutor(6) as ex:   # 자막마다 4장(12/10 한 번에 뽑고 Vision은 한 번에 묻는다)
        frames = dict(zip([i for i, _ in todo], ex.map(grab, todo)))
    VH = vision_heads([f for fr in frames.values() for _, f in fr])
    for i, s in todo:
        fs = []
        for t, f in frames[i]:
            y = yunet_faces(v, t, f)
            fs += (y if y is not None else faces(v, t, cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2GRAY))) + VH.get(f, [])
        fs = in_video(real_faces(fs), seg_rect_at(c, s['a']))
        if hit(fs, center(s), xr=xrange_(s)):
            bad.append((i, s, fs))
    import shutil; shutil.rmtree(tmp, ignore_errors=True)
    return c, bad


def check(v):
    c, bad = scan(v)
    if c is None:
        print('FACE SKIP cues.json 없음(make_short.py 편 아님)'); return 0
    for i, s, fs in bad:
        print(f'  {s["a"]:.1f}s 자막 가운데 y {center(s)} ← 얼굴 {[(f[1], f[3]) for f in fs]} "{s["text"][:16]}"')
    print(f'FACE FAIL 자막 {len(bad)}개가 얼굴 위 → sub_face.py fix 편.json 완성.mp4 후 다시 렌더' if bad else 'FACE PASS')
    return 1 if bad else 0


def pick_y(fs, top):
    """얼굴(fs: (x0, y0, x1, y1))을 안 가리고 쇼츠 아래 UI 자리(UI_LINE 아래)에도 안 들어가는 자막 가운데 y. 턱 아래 → 얼굴 위 → 제목 띠 바로 밑 순서."""
    lim = min(SAFE_BOTTOM - 45, UI_LINE - HALF)
    lows = [min(lim, max(f[3] for f in fs) + HALF + 20)]
    highs = [min(f[1] for f in fs) - HALF - 20]
    cands = [y for y in lows + highs if y >= top + HALF + 30] + [top + HALF + 30]
    return next((y for y in cands if not hit(fs, y) and y <= lim), cands[-1])


def fix(ep, v):
    c, bad = scan(v)
    if not bad:
        print('FACE PASS 고칠 것 없음'); return 0
    cfg = json.load(open(ep))
    cuts = list(c['cuts'])
    rs = c.get('rank_starts')
    if rs and len(rs) == len(cfg['segments']):  # 12/08 tw21: end_card가 있으면 cuts 끝에 마지막 구간 끝이 붙어 아래 짝 나누기가 엉뚱한 구간을 고쳤다 → 구간 시작을 그대로 쓴다
        cuts = list(rs[1:])
    elif rs and len(rs) == len(cfg['segments']) - 1 and not cfg['segments'][0].get('rank'):  # 12/09 vetdog5: 순위 없는 맨 앞 미리보기는 rank_starts에 없어 한 칸씩 밀렸다
        cuts = list(rs)
    elif len(cuts) > len(cfg['segments']) - 1:  # 검은 전환 화면이 있으면 컷이 (구간 끝, 전환 끝) 쌍으로 적힌다 → 전환 끝만 구간 시작
        cuts = cuts[1::2]
    starts = [0.0] + cuts + [c['total']]  # cuts에는 0이 없다
    top = c['top']
    changed = set()
    for i, s, fs in bad:
        k = max(j for j, a in enumerate(starts[:-1]) if a <= s['a'] + 1e-3)
        seg = cfg['segments'][k]
        seg['line_y'] = cy = int(pick_y(fs, top))
        seg['sub_y'] = cy - 130
        if s.get('style') in ('narr', 'narry'):  # 설명 자막은 line_y가 아니라 narr_y를 읽는다(make_short.py)
            seg['narr_y'] = cy
        changed.add(k)
        print(f'  구간 {k}: 자막 가운데 y {center(s)} → {cy}')
    json.dump(cfg, open(ep, 'w'), ensure_ascii=False, indent=1)
    print(f'FACE FIXED 구간 {sorted(changed)} → 다시 렌더한다')
    return 0


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['check']:
        sys.exit(check(a[1]))
    if a[:1] == ['fix']:
        sys.exit(fix(a[1], a[2]))
    if a[:1] == ['pick']:   # 시험용: pick '[[x0,y0,x1,y1],...]' 제목띠아래y → 고를 자막 가운데 y
        print(json.dumps({'y': int(pick_y([tuple(f) for f in json.loads(a[1])], int(a[2]))), 'half': HALF, 'ui': UI_LINE})); sys.exit(0)
    print(__doc__); sys.exit(2)
