#!/usr/bin/env python3
"""구간 경계가 사람 말 한가운데를 자르지 않게 잡는다(12/05 사용자 "사람이 말을 하다가 말어 전부 다").
원본 목소리(demucs vocals, 없으면 원본 소리)를 whisper로 받아써 말 덩어리(문장)를 찾고
(목소리 크기로 찾으면 예능은 말이 쉬지 않아 40초짜리 한 덩어리가 된다, 12/05 실측)
구간 시작·끝이 덩어리 안에 있으면 덩어리 끝까지 늘린다(앞으로 최대 MAX_BACK, 뒤로 최대 MAX_FWD).
너무 길면 반대로 그 말을 빼는 쪽(시작은 덩어리 뒤, 끝은 덩어리 앞)으로 민다.
  speech_snap.py episodes/x.json            검사만: 말 잘린 경계 목록, RESULT: OK | FAIL n
  speech_snap.py episodes/x.json --fix      고쳐서 같은 파일에 쓴다(자막 시각도 구간에 맞춤)
make_short.py 순위형(segments[].src) 편 전용. gate.py가 --ep로 검사를 부른다.
"""
import argparse, json, os, subprocess, sys, tempfile

SR = 16000
HOP = 0.02
GAP = 0.25        # 이 틈보다 짧은 쉼은 한 덩어리
MARGIN = 0.12     # 경계가 덩어리 끝에서 이만큼 안쪽이면 잘린 것으로 본다
MAX_BACK = 2.0
MAX_FWD = 3.0
PAD = 0.15        # 늘린 경계는 말 끝 뒤 여유


WH = """
import mlx_whisper, json, sys
r = mlx_whisper.transcribe(sys.argv[1], path_or_hf_repo='mlx-community/whisper-large-v3-turbo', language=sys.argv[3],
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


def snap(seg, R, prev_end=None):
    a, b = seg['src']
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ep'); ap.add_argument('--fix', action='store_true')
    x = ap.parse_args()
    e = json.load(open(x.ep))
    segs = [s for s in e.get('segments', []) if 'src' in s]
    if not segs or not e.get('source'):
        print('RESULT: OK 0 (src 구간 없음)'); return
    lo = (min(s['src'][0] for s in segs) - 5) // 30 * 30; hi = (max(s['src'][1] for s in segs) // 30 + 1) * 30  # 30초 단위라 고친 뒤 다시 재도 같은 받아쓰기
    R = [u[:2] for u in utterances(e['source'], max(0, lo), hi, e.get('src_lang', 'ko'))]
    bad = []
    for i, s in enumerate(segs):
        for k, t in (('시작', s['src'][0]), ('끝', s['src'][1])):
            r = inside(t, R)
            if r: bad.append((i, k, t, r))
    for i, k, t, r in bad:
        print(f'구간 {i} {k} {t:.2f}초가 말 {r[0]:.2f}~{r[1]:.2f} 한가운데')
    if x.fix:
        pe = None
        for s in segs:
            a0, b0 = s['src']
            na, nb = snap(s, R, pe)
            if pe is not None and na < pe and a0 >= pe - 1.0: na = pe
            pe = nb
            s['src'] = [na, nb]
            for sub in s.get('subs', []):
                sub[0] = max(sub[0], na); sub[1] = min(sub[1], nb)
            if s.get('subs'):
                s['subs'][0][0] = na if abs(s['subs'][0][0] - a0) < 0.1 else s['subs'][0][0]
                s['subs'][-1][1] = nb if abs(s['subs'][-1][1] - b0) < 0.1 else s['subs'][-1][1]
                s['subs'] = [u for u in s['subs'] if u[1] - u[0] > 0.3]
        # 겹친 이웃 구간은 앞 구간 끝을 뒤 구간 시작까지만
        for p, q in zip(segs, segs[1:]):
            if p['src'][1] > q['src'][0] and p['src'][0] < q['src'][0]:
                if inside(q['src'][0], R) is None:
                    p['src'][1] = q['src'][0]
                    for u in p.get('subs', []): u[1] = min(u[1], p['src'][1])
        json.dump(e, open(x.ep, 'w'), ensure_ascii=False, indent=1)
        left = [(i, k) for i, s in enumerate(segs) for k, t in (('시작', s['src'][0]), ('끝', s['src'][1])) if inside(t, R)]
        print(f'고침 {len(bad)}곳 → 남은 잘림 {len(left)}곳')
        print('RESULT: OK' if not left else f'RESULT: FAIL {len(left)}')
        sys.exit(1 if left else 0)
    print('RESULT: OK' if not bad else f'RESULT: FAIL {len(bad)} 말 잘린 경계')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
