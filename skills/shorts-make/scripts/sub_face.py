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
HALF = 55           # 자막 한 줄 박스 반 높이
CASC = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')


def faces(v, t):
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, 'f.jpg')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', v, '-frames:v', '1', f], check=True)
        g = cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2GRAY)
    # 얼굴 상자 위 15%는 이마라 자막이 걸려도 된다 → 눈썹~턱만 센다
    return [(x, y + int(h * 0.15), x + w, y + h) for x, y, w, h in CASC.detectMultiScale(g, 1.1, 6, minSize=(120, 120))]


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
    for i, s in enumerate(c['subs']):
        if s.get('style') == 'animlabel':  # 원본 이름표를 같은 자리에 다시 쓴 것(12/05) — 자리를 옮기면 원본과 어긋난다
            continue
        fs = []
        for k in range(4):  # haar는 한 장에서 놓치기 쉬워 4장을 합친다
            t = s['a'] + (s['b'] - s['a']) * (k + 0.5) / 4
            fs += faces(v, min(t, s['b'] - 0.05))
        if hit(fs, center(s), xr=xrange_(s)):
            bad.append((i, s, fs))
    return c, bad


def check(v):
    c, bad = scan(v)
    if c is None:
        print('FACE SKIP cues.json 없음(make_short.py 편 아님)'); return 0
    for i, s, fs in bad:
        print(f'  {s["a"]:.1f}s 자막 가운데 y {center(s)} ← 얼굴 {[(f[1], f[3]) for f in fs]} "{s["text"][:16]}"')
    print(f'FACE FAIL 자막 {len(bad)}개가 얼굴 위 → sub_face.py fix 편.json 완성.mp4 후 다시 렌더' if bad else 'FACE PASS')
    return 1 if bad else 0


def fix(ep, v):
    c, bad = scan(v)
    if not bad:
        print('FACE PASS 고칠 것 없음'); return 0
    cfg = json.load(open(ep))
    starts = [0.0] + list(c['cuts']) + [c['total']]  # cuts에는 0이 없다
    top = c['top']
    changed = set()
    for i, s, fs in bad:
        k = max(j for j, a in enumerate(starts[:-1]) if a <= s['a'] + 1e-3)
        seg = cfg['segments'][k]
        lows = [min(SAFE_BOTTOM - 45, max(f[3] for f in fs) + HALF + 20)]       # 턱 아래
        cands = lows + [top + HALF + 30]                                             # 제목 띠 바로 밑
        cy = next((y for y in cands if not hit(fs, y) and y <= SAFE_BOTTOM - 45), cands[-1])
        seg['line_y'] = cy = int(cy)
        seg['sub_y'] = cy - 130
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
    print(__doc__); sys.exit(2)
