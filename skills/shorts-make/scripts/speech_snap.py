#!/usr/bin/env python3
"""구간 경계가 사람 말 한가운데를 자르지 않게 잡는다(12/05 사용자 "사람이 말을 하다가 말어 전부 다").
원본 목소리(demucs vocals, 없으면 원본 소리)를 whisper로 받아써 말 덩어리(문장)를 찾고
(목소리 크기로 찾으면 예능은 말이 쉬지 않아 40초짜리 한 덩어리가 된다, 12/05 실측)
구간 시작·끝이 덩어리 안에 있으면 덩어리 끝까지 늘린다(앞으로 최대 MAX_BACK, 뒤로 최대 MAX_FWD).
너무 길면 반대로 그 말을 빼는 쪽(시작은 덩어리 뒤, 끝은 덩어리 앞)으로 민다.
  speech_snap.py episodes/x.json            검사만: 말 잘린 경계 목록, RESULT: OK | FAIL n
  speech_snap.py episodes/x.json --fix      고쳐서 같은 파일에 쓴다(자막 시각도 구간에 맞춤)
모든 렌더러 설정 형식을 읽는다(12/05 사용자 "항상 문장끝으로 짜르도록해"):
  segments[].src + source(make_short) · segs[{a,b}] + src(국뽕·vb) · keep[[a,b]] + src(가무리)
  clips[{src_in,src_out}] + src_file(외국인3) · src_in + dur + src(국뽕 한 컷) · start + dur + source(직캠)
렌더러는 시작할 때 ensure(설정 경로)를 불러 고친 뒤 렌더한다. 고쳐도 남으면 렌더를 멈춘다. gate.py도 같은 검사를 한다.
"""
import argparse, json, os, subprocess, sys, tempfile

SR = 16000
MARGIN = 0.12     # 경계가 덩어리 끝에서 이만큼 안쪽이면 잘린 것으로 본다
MAX_BACK = 2.0
MAX_FWD = 3.0
PAD = 0.15        # 늘린 경계는 말 끝 뒤 여유


WH = """
import mlx_whisper, json, sys
r = mlx_whisper.transcribe(sys.argv[1], path_or_hf_repo='mlx-community/whisper-large-v3-turbo', language=sys.argv[3] or None,
    word_timestamps=True, condition_on_previous_text=False, no_speech_threshold=0.5)
off = float(sys.argv[2])
json.dump([[round(x['start'] + off, 2), round(x['end'] + off, 2), x['text']] for x in r['segments']], open(sys.argv[4], 'w'), ensure_ascii=False)
"""


def utterances(src, a, b, lang='ko'):
    """원본 목소리(demucs 분리본이 있으면 그것)를 받아써 말 덩어리 [시작, 끝, 글]. <원본>.utter.json에 쌓아 둔다."""
    cache = src + '.utter.json'
    C = json.load(open(cache)) if os.path.exists(cache) else {}
    key = f'{a:.0f}-{b:.0f}'
    if key not in C:
        voc = [p for p in (src + '.sep/htdemucs/src/vocals.wav', src + '.sep/htdemucs/vocals.wav') if os.path.exists(p)]
        with tempfile.TemporaryDirectory() as d:
            w, o, py = (os.path.join(d, n) for n in ('v.wav', 'u.json', 'w.py'))
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(a), '-to', str(b), '-i', (voc or [src])[0],
                            '-ac', '1', '-ar', str(SR), w], check=True)
            open(py, 'w').write(WH)
            subprocess.run(['uv', 'run', '-q', '--no-project', '--with', 'mlx-whisper', 'python', py, w, str(a), lang, o],
                           check=True, stderr=subprocess.DEVNULL)
            C[key] = json.load(open(o))
        json.dump(C, open(cache, 'w'), ensure_ascii=False)
    # 0.25초 넘게 이어지는 말만(받아쓰기가 지어내는 짧은 '아' 반복 제외)
    return [u for u in C[key] if u[1] - u[0] > 0.25]


def inside(t, R):
    for r in R:
        if r[0] + MARGIN < t < r[1] - MARGIN: return r


def snap(a, b, R, prev_end=None):
    na, nb = a, b
    r = inside(a, R)
    if r:
        back = r[0] - 0.05
        na = back if a - r[0] <= MAX_BACK and (prev_end is None or back >= prev_end - 0.01 or prev_end <= a - 1.0) else r[1] + 0.05
    r = inside(b, R)
    if r:
        nb = r[1] + PAD if r[1] - b <= MAX_FWD else r[0] - 0.05
        if inside(nb, R): nb = r[1] + 0.02   # 바로 다음 사람 말이 붙어 있으면 그 앞에서 끊는다
    if nb - na < 0.6: na, nb = a, b   # 남는 게 없으면 손대지 않고 검사에서 걸리게 둔다
    return round(na, 2), round(nb, 2)


class Cut:
    """원본 기준 [a, b] 한 구간. 읽기·쓰기를 설정 형식마다 감싼다."""
    def __init__(self, get, put, subs=None, seg=None):
        self.get, self.put, self.subs, self.seg = get, put, subs, seg
    a = property(lambda s: s.get()[0]); b = property(lambda s: s.get()[1])


def cuts(e):
    """(원본 파일, [Cut]) — 원본 기준 구간이 없으면 (None, [])."""
    def pair(d, ka, kb):
        return Cut(lambda: (d[ka], d[kb]), lambda a, b: d.update({ka: a, kb: b}))
    src = lambda *ks: next((e[k] for k in ks if isinstance(e.get(k), str)), None)
    if any('src' in x for x in e.get('segments', [])):
        top = src('source', 'src')
        # 원본 소리를 끈 구간(orig_vol 0, 내레이션만 들림)은 말이 잘려도 안 들려 건너뛴다.
        # 구간마다 다른 원본(source)이면 맨 위 원본 대사로 재면 엉뚱하게 밀린다 → 같은 원본 구간만 본다(12/05 R15 오도리동 구간이 애니 화면으로 밀림)
        L = [x for x in e['segments'] if 'src' in x and x.get('orig_vol', 1) > 0 and x.get('source', top) == top]
        return top, [Cut(lambda x=x: x['src'], lambda a, b, x=x: x.__setitem__('src', [a, b]), x.get('subs'), x) for x in L]
    if e.get('segs') and isinstance(e['segs'][0], dict) and 'a' in e['segs'][0]:
        return src('src', 'src_file', 'source'), [pair(x, 'a', 'b') for x in e['segs']]
    if e.get('keep'):
        return src('src', 'src_file', 'source'), [Cut(lambda x=x: x, lambda a, b, x=x: x.__setitem__(slice(0, 2), [a, b])) for x in e['keep']]
    if e.get('clips') and isinstance(e['clips'][0], dict) and 'src_in' in e['clips'][0] and 'ref_in' not in e['clips'][0]:
        return src('src_file', 'src', 'source'), [pair(x, 'src_in', 'src_out') for x in e['clips']]
    if isinstance(e.get('src'), list) and len(e['src']) == 2 and isinstance(e.get('source'), str):   # 포맷 S dubclip(12/11): 원본 한 구간 src [a, b]
        return e['source'], [Cut(lambda: e['src'], lambda a, b: e.__setitem__('src', [a, b]))]
    if isinstance(e.get('cut'), list) and len(e['cut']) == 2:
        return src('source', 'src', 'src_file'), [Cut(lambda: e['cut'], lambda a, b: e.__setitem__('cut', [a, b]))]
    for k0 in ('src_in', 'start'):
        if isinstance(e.get(k0), (int, float)) and isinstance(e.get('dur'), (int, float)):
            def put(a, b, k0=k0):
                e[k0], e['dur'] = a, round(b - a, 2)
            return src('src', 'source', 'src_file'), [Cut(lambda k0=k0: (e[k0], e[k0] + e['dur']), put)]
    return None, []


def follow(e, old, new):
    """구간이 바뀐 만큼 다른 시각도 따라 옮긴다.
    출력 기준(t0·t1: vb·국뽕 한 컷 자막·나레이션·스포트라이트)은 옛 출력 초 → 원본 초 → 새 출력 초로,
    원본 기준(a·b, src0·src1: 국뽕·외국인3 자막·나레이션)은 그 말이 든 구간 안으로 자른다."""
    acc = lambda L: [sum(b - a for a, b in L[:i]) for i in range(len(L))]
    oa, na = acc(old), acc(new)
    def out(t):
        k = max([i for i in range(len(old)) if oa[i] <= t + 1e-6] or [0])
        s = old[k][0] + (t - oa[k])
        return round(na[k] + min(max(s - new[k][0], 0), new[k][1] - new[k][0]), 2)
    def inn(a, b):
        m = (a + b) / 2
        k = min(range(len(old)), key=lambda i: 0 if old[i][0] <= m <= old[i][1] else min(abs(m - old[i][0]), abs(m - old[i][1])))
        return round(max(a, new[k][0]), 2), round(min(b, new[k][1]), 2)
    def walk(x):
        if isinstance(x, dict):
            if 't0' in x and 't1' in x and isinstance(x['t0'], (int, float)): x['t0'], x['t1'] = out(x['t0']), out(x['t1'])
            for ka, kb in (('a', 'b'), ('src0', 'src1')):
                if ka in x and kb in x and isinstance(x[ka], (int, float)) and 'crop_cx' not in x and x is not e: x[ka], x[kb] = inn(x[ka], x[kb])
            for v in x.values(): walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    for k in ('subs', 'narr', 'narration', 'spot', 'texts', 'lines'):
        if k in e: walk(e[k])


def fix(e, C, R):
    old = [(c.a, c.b) for c in C]
    pe = None
    cn = [i + 1 < len(C) and abs(C[i].b - C[i + 1].a) < 0.01 for i in range(len(C))]   # 12/06 이어진 조각(같은 원본 연속, 화면만 바뀜)은 컷이 아니라 경계를 건드리지 않는다
    for ci, c in enumerate(C):
        a0, b0 = c.a, c.b
        na, nb = snap(a0, b0, R, pe)
        if ci > 0 and cn[ci - 1]: na = a0
        if cn[ci]: nb = b0
        if pe is not None and na < pe and a0 >= pe - 1.0: na = pe
        pe = nb
        c.put(na, nb)
        for f in (c.seg or {}).get('sfx', []):     # 구간 효과음은 시작 기준 초(음수는 끝 기준이라 둠)
            if isinstance(f, list) and len(f) > 1 and isinstance(f[1], (int, float)) and f[1] >= 0:
                f[1] = round(max(0, f[1] - (na - a0)), 3)
        S = c.subs
        if S:                                    # make_short 구간 자막(원본 기준 초)
            for u in S:
                u[0] = max(u[0], na); u[1] = min(u[1], nb)
            S[0][0] = na if abs(S[0][0] - a0) < 0.1 else S[0][0]
            S[-1][1] = nb if abs(S[-1][1] - b0) < 0.1 else S[-1][1]
            S[:] = [u for u in S if u[1] - u[0] > 0.3]
    for p, q in zip(C, C[1:]):                  # 겹친 이웃은 앞 구간 끝을 뒤 구간 시작까지만
        if p.b > q.a and p.a < q.a and inside(q.a, R) is None:
            p.put(p.a, q.a)
            for u in p.subs or []: u[1] = min(u[1], q.a)
    if not any(c.subs for c in C) and 'keep' not in e:   # make_short·가무리(원본 기준 t0) 외 형식
        follow(e, old, [(c.a, c.b) for c in C])


def run(path, do_fix=False, quiet=False):
    """고친 뒤(do_fix) 남은 잘림 수. 원본 구간이 없거나 원본 파일이 없으면 0."""
    e = json.load(open(path))
    if e.get('speech_snap') == 'pre':           # 원본 조각을 자를 때 이미 snap_span으로 맞춘 편(동물 이어 붙이기)
        print('RESULT: OK (조각 단계에서 맞춤)'); return 0
    if any(isinstance(c, dict) and 'ref_in' in c for c in e.get('clips', [])):
        print('RESULT: OK (참고 3종 비교 복제 전용, 새 편 금지)'); return 0
    if e.get('renderer') == 'copy_chiangmai.py' and not e.get('keep_src_audio'):   # 12/06 치앙마이 포맷: 원본 소리 전부 빼고 음악만
        print('RESULT: OK (원본 소리 전부 끔, 잘린 말이 안 들림)'); return 0
    if e.get('renderer') == 'scripts/build_newsmotion.py':   # 12/11 사진+그래픽 모션 해설형: 스톡 영상 소리는 전부 끄고 장면 길이 = 우리 내레이션 길이
        print('RESULT: OK (스톡 소리 끔, 장면 길이 = 우리 내레이션 길이)'); return 0
    if e.get('renderer') == 'scripts/build_itemguide.py' and e.get('segments') and all(x.get('type') in ('photo', 'diagram') and 'src' not in x for x in e['segments']):
        # 12/11 상품 안내형: 원본 영상 없이 사진·도식 + 우리 TTS. 장면 길이를 TTS 길이에서 재서 말이 잘릴 수 없다
        print('RESULT: OK (원본 영상 없음, 장면 길이 = 우리 내레이션 길이)'); return 0
    sp, C = cuts(e)
    if sp and not C and e.get('segments') and all('src' in x for x in e['segments']):
        print('RESULT: OK (모든 구간 원본 소리 끔·다른 원본, 잘린 말이 안 들림)'); return 0
    if not C or not sp:
        print('RESULT: FAIL 원본 구간 형식을 모름 → speech_snap.cuts()에 형식 추가'); return 1
    if not os.path.isabs(sp) and not os.path.exists(sp):
        sp = os.path.join(os.path.dirname(os.path.abspath(path)), '..', sp)
    if not os.path.exists(sp):
        print(f'RESULT: FAIL 원본 파일 없음 {sp}'); return 1
    lo = (min(c.a for c in C) - 5) // 30 * 30; hi = (max(c.b for c in C) // 30 + 1) * 30  # 30초 단위라 고친 뒤 다시 재도 같은 받아쓰기
    R = [u[:2] for u in utterances(sp, max(0, lo), hi, e.get('src_lang', ''))]
    joined = lambda i, k: (k == '시작' and i > 0 and abs(C[i - 1].b - C[i].a) < 0.01) or (k == '끝' and i + 1 < len(C) and abs(C[i].b - C[i + 1].a) < 0.01)
    bad = lambda: [(i, k, t, inside(t, R)) for i, c in enumerate(C) for k, t in (('시작', c.a), ('끝', c.b)) if inside(t, R) and not joined(i, k)]
    B = bad()
    for i, k, t, r in B:
        print(f'구간 {i} {k} {t:.2f}초가 말 {r[0]:.2f}~{r[1]:.2f} 한가운데')
    if do_fix and B:
        fix(e, C, R)
        json.dump(e, open(path, 'w'), ensure_ascii=False, indent=1)
        left = bad()
        print(f'고침 {len(B)}곳 → 남은 잘림 {len(left)}곳')
        B = left
    print('RESULT: OK' if not B else f'RESULT: FAIL {len(B)} 말 잘린 경계')
    return len(B)


def snap_span(src, a, b, lang='', prev_end=None):
    """원본 파일 한 조각 [a, b]를 문장 끝으로 맞춰 돌려준다. 조각을 잘라 이어 붙이는 스크립트(an_*.py)용.
    같은 원본의 앞 조각 끝을 prev_end로 주면 겹치지 않게 한다(같은 말 두 번 방지).
    조각 길이가 바뀌므로 편 JSON의 구간·자막 시각은 이어 붙인 위치(marks)로 계산해야 한다. 숫자를 박아 두지 않는다."""
    R = [u[:2] for u in utterances(src, max(0, (a - 5) // 30 * 30), (b // 30 + 1) * 30, lang)]
    na, nb = snap(a, b, R, prev_end)
    if prev_end is not None and na < prev_end: na = prev_end
    if inside(na, R) or inside(nb, R):
        sys.exit(f'{src} {a}~{b} 말 한가운데서 잘림이 남음. 구간을 손으로 옮기세요')
    return na, nb


def ensure(path):
    """렌더러가 시작할 때 부른다. 경계를 문장 끝으로 고쳐 쓰고, 남으면 렌더를 멈춘다."""
    if run(path, do_fix=True):
        sys.exit('말 한가운데서 잘린 컷이 남아 렌더를 멈춥니다. 구간을 손으로 옮기세요(speech_snap.py)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ep'); ap.add_argument('--fix', action='store_true')
    x = ap.parse_args()
    sys.exit(1 if run(x.ep, x.fix) else 0)


if __name__ == '__main__':
    main()
