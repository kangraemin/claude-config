"""영상·소리 업계 표준 방식 묶음(12/10 skillopt, 사용자 "ffmpeg 고수들이 전세계에서 제일 많이 쓰는 방법 도입해").
지적의 원인에 닿는 것만 넣었다. 공식 문서 링크와 각 방식이 막는 지적 번호는 references/std-methods.md.

- loudnorm_2pass   : EBU R128 2-pass(측정 → measured_* + linear=true). 한 번만 돌리면 동적 압축이 걸려 소리가 출렁인다(42·45·46).
- sidechain_graph  : 말소리를 열쇠로 배경음악을 누른다(sidechaincompress). 말 나올 때만 음악이 내려간다(42 "bgm이 너무 커", 45·46).
- scene_bounds     : PySceneDetect AdaptiveDetector 장면 경계(없으면 ffmpeg scdet). 짧은 컷 정리 때 다음 장면이 한두 프레임 새지 않게.
- fix_short_segments: 렌더 전에 2초 안 되는 컷을 늘리거나 이웃에 붙인다(37·44·53 "컷단위가 짧아", "최소 2초").
- extend_end_to_silence: 마지막 컷을 목소리(demucs)가 멎는 곳까지 늘린다(35 "맨끝에 말이 좀 짤린다").
- output_check     : +faststart(moov 앞), yuv420p, BT.709 태그, 고정 프레임(CFR).
- measure          : ebur128(I·TP), scdet(최단 컷·2초 미만 수), blackdetect, freezedetect, silencedetect, SSIM·VMAF.
"""
import json, os, re, struct, subprocess, sys, tempfile

D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
REPO = '/Users/ram/programming/vibecoding/쇼츠'
LN_I, LN_TP, LN_LRA = -14.0, -1.5, 11.0   # -14 LUFS: 쇼츠 업계 관례(유튜브 공식 수치 아님, std-methods.md). TP -1.5: gate 상한 -1 dBTP보다 0.5dB 여유
SEG_MIN = 2.0
EXEMPT = ('flash', 'freeze', 'card')     # gate.BREAK_LEN이 길이를 보는 끊기(req_checks.seg_min_fail과 같은 예외)


def sh(*c, check=False):
    r = subprocess.run([str(x) for x in c], capture_output=True, text=True)
    if check and r.returncode: raise RuntimeError(f'{c[0]} 실패: {r.stderr[-400:]}')
    return r


def dur(p):
    return float(sh('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p).stdout.strip() or 0)


# ---------- 소리 ----------
def _ln_json(txt):
    m = re.findall(r'\{[^{}]*"input_i"[^{}]*\}', txt, re.S)
    return json.loads(m[-1]) if m else None


def loudnorm_measure(p, I=LN_I, TP=LN_TP, LRA=LN_LRA, pre=''):
    r = sh('ffmpeg', '-hide_banner', '-nostats', '-i', p, '-vn', '-af', pre + f'loudnorm=I={I}:TP={TP}:LRA={LRA}:print_format=json', '-f', 'null', '-')
    j = _ln_json(r.stderr)
    if not j: raise RuntimeError('loudnorm 측정 실패: ' + r.stderr[-300:])
    return j


def ebur128(p):
    """통합 음량 I(LUFS)·트루피크(dBTP)·LRA. ffmpeg ebur128 peak=true 요약 줄."""
    r = sh('ffmpeg', '-hide_banner', '-nostats', '-i', p, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-')
    s = r.stderr[r.stderr.rfind('Summary:'):]
    g = lambda k: float(re.search(k + r':\s*(-?[\d.]+|-inf)', s).group(1).replace('-inf', '-120'))
    return {'I': g('I'), 'LRA': g('LRA'), 'TP': g('Peak')}


def loudnorm_2pass(inp, out=None, I=LN_I, TP=LN_TP, LRA=LN_LRA):
    """2-pass 음량 맞춤. 영상은 그대로 복사(-c:v copy), +faststart. 트루피크가 TP를 넘으면 넘은 만큼 낮춰 다시 쓴다.
    올릴 양만큼 올리면 피크가 TP를 넘는 소리(조용한 말 + 짧은 큰 소리)는 loudnorm이 linear를 못 하고 dynamic으로 빠져 목표에 못 미친다
    (12/10 nm22 측정 -18.7 → -16.0 LUFS). 그때는 먼저 alimiter로 짧은 피크만 깎고 다시 재서 linear로 맞춘다(방송 마스터링 관례: 리미터 → 음량)."""
    out = out or inp
    pre = ''
    m = m0 = loudnorm_measure(inp, I, TP, LRA)
    for _ in range(3):   # 리미터가 피크와 함께 음량도 조금 내리므로 다시 재서 천장을 다시 잡는다
        need = I - float(m['input_i'])
        if float(m['input_tp']) + need <= TP: break
        ceil_db = TP - need - 0.5
        if ceil_db >= 0: break
        pre = f'alimiter=limit={max(0.0625, 10 ** (ceil_db / 20)):.4f}:attack=5:release=50:level=false,'
        m = loudnorm_measure(inp, I, TP, LRA, pre)
    af = (pre + f"loudnorm=I={I}:TP={TP}:LRA={LRA}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true:print_format=json,aresample=48000")
    tmp = out + '.ln.mp4'
    def enc(filt):
        r = sh('ffmpeg', '-y', '-hide_banner', '-nostats', '-i', inp, '-map', '0:v?', '-map', '0:a', '-c:v', 'copy', '-af', filt,
               '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', tmp, check=True)
        return _ln_json(r.stderr)
    j2 = enc(af)
    after = ebur128(tmp)
    if after['TP'] > TP + 0.3:   # aac 인코딩·linear 미달로 넘친 만큼만 낮춘다(리미터 대신 선형 → 소리 모양 그대로)
        j2 = enc(af + f",volume={TP - after['TP'] - 0.2:.2f}dB")
        after = ebur128(tmp)
    os.replace(tmp, out)
    return {'before': {'I': float(m0['input_i']), 'TP': float(m0['input_tp']), 'LRA': float(m0['input_lra'])},
            'after': after, 'linear': (j2 or {}).get('normalization_type') == 'linear', 'limiter': bool(pre)}


def sidechain_graph(main, key, out, threshold=0.03, ratio=6, attack=15, release=350):
    """배경음악(main)을 말소리(key)로 누른다. threshold 0.03(-30dBFS) 넘는 말이 나오면 ratio 6:1로.
    attack 15ms·release 350ms: 말 첫소리 전에 내려가고 문장 사이에 펌핑 없이 올라오는 방송 더킹 관례 범위(std-methods.md)."""
    return f'{main}{key}sidechaincompress=threshold={threshold}:ratio={ratio}:attack={attack}:release={release}:makeup=1:detection=rms{out}'


def voice_bgm_gap(voice, bgm, spans=None):
    """말소리 파일과 배경음악 파일(같은 길이)의 말 나오는 칸 기준 음량 차(dB, 클수록 음악이 작음)."""
    a, b = ebur128(voice)['I'], ebur128(bgm)['I']
    return round(a - b, 2)


# ---------- 장면 ----------
SD_PY = r'''
import sys, json
from scenedetect import open_video, SceneManager
from scenedetect.detectors import AdaptiveDetector
v = open_video(sys.argv[1]); a, b = float(sys.argv[2]), float(sys.argv[3])
sm = SceneManager(); sm.add_detector(AdaptiveDetector())
v.seek(a); sm.detect_scenes(v, end_time=b)
print(json.dumps([s[0].get_seconds() for s in sm.get_scene_list()[1:]]))
'''


def scene_bounds(src, a=0.0, b=None, prefer='pyscenedetect'):
    """원본 [a, b] 안의 장면 경계(초). PySceneDetect AdaptiveDetector(uv로 py3.12 환경), 실패하면 ffmpeg scdet(threshold 10)."""
    b = b if b is not None else dur(src)
    if prefer == 'pyscenedetect':
        with tempfile.TemporaryDirectory() as d:
            py = os.path.join(d, 'sd.py'); open(py, 'w').write(SD_PY)
            r = sh('uv', 'run', '-q', '--no-project', '--python', '3.12', '--with', 'scenedetect==0.7.4', '--with', 'opencv-python-headless', 'python', py, src, a, b)
            try: return [round(t, 3) for t in json.loads(r.stdout.strip().splitlines()[-1]) if a < t < b]
            except Exception: pass
    return [round(a + t, 3) for t in scdet(src, a, b)]


def scdet(p, a=0.0, b=None, th=10):
    args = ['ffmpeg', '-hide_banner', '-nostats', '-ss', f'{a}'] + (['-to', f'{b}'] if b else []) + ['-i', p, '-an', '-vf', f'scale=320:-2,scdet=threshold={th}', '-f', 'null', '-']
    r = sh(*args)
    return [float(x) for x in re.findall(r'lavfi\.scd\.time:\s*([\d.]+)', r.stderr)]


# ---------- 짧은 컷 ----------
def _segs(e):
    if isinstance(e.get('segments'), list): return 'segments', [s for s in e['segments'] if isinstance(s, dict)]
    if isinstance(e.get('segs'), list): return 'segs', [s for s in e['segs'] if isinstance(s, dict)]
    return None, []


def _span(s):
    if isinstance(s.get('src'), list) and len(s['src']) >= 2: return 'src', float(s['src'][0]), float(s['src'][1])
    if s.get('a') is not None and s.get('b') is not None: return 'ab', float(s['a']), float(s['b'])
    if s.get('dur') is not None and s.get('type') == 'draw': return 'dur', 0.0, float(s['dur'])
    return None, None, None


def _put(s, kind, a, b):
    if kind == 'src': s['src'] = [round(a, 2), round(b, 2)] + list(s['src'][2:])
    elif kind == 'ab': s['a'], s['b'] = round(a, 2), round(b, 2)
    elif kind == 'dur': s['dur'] = round(b - a, 2)


def fix_short_segments(e, src_dur=None, bounds=None, min_len=SEG_MIN):
    """2초 안 되는 컷을 렌더 전에 고친다(편 JSON을 바꿔 돌려줌, 바꾼 내용 목록).
    1) 같은 원본에서 바로 이어지는 다음 컷이 있으면 합친다. 2) 뒤로 늘린다(다음 컷 시작·원본 끝·장면 경계 앞까지).
    3) 모자라면 앞으로 늘린다(앞 컷 끝까지). 끊기(flash·freeze·card)는 gate.BREAK_LEN 길이를 따르므로 건드리지 않는다.
    bounds: 원본 장면 경계 목록 — 늘린 끝이 경계를 0.3초 넘게 지나면 다음 장면 조각이 새므로 경계까지만 늘리고 앞쪽으로 채운다."""
    key, S = _segs(e)
    if not key: return e, []
    log = []
    i = 0
    while i < len(S):
        s = S[i]
        kind, a, b = _span(s)
        if kind is None or any(s.get(k) for k in EXEMPT): i += 1; continue
        sp = float(s.get('speed') or 1.0)
        L = (b - a) / sp
        if L >= min_len - 0.05: i += 1; continue
        need = (min_len + 0.05) * sp - (b - a)
        same = lambda o: o is not None and o.get('source', e.get('source')) == s.get('source', e.get('source'))
        nxt = S[i + 1] if i + 1 < len(S) else None
        prv = S[i - 1] if i > 0 else None
        if kind != 'dur' and nxt is not None and same(nxt) and _span(nxt)[0] == kind and abs(_span(nxt)[1] - b) < 0.05 and not any(nxt.get(k) for k in EXEMPT) \
                and (nxt.get('rank') == s.get('rank')) and float(nxt.get('speed') or 1.0) == sp:
            nb = _span(nxt)[2]
            subs = (s.get('subs') or []) + (nxt.get('subs') or [])
            _put(s, kind, a, nb)
            if subs: s['subs'] = subs
            S.pop(i + 1); e[key] = [x for x in e[key] if x is not nxt]
            log.append(f'{i}번 {L:.1f}초 → 다음 컷과 합침 {(nb - a) / sp:.1f}초')
            continue
        if kind == 'dur':
            _put(s, kind, 0, min_len + 0.05); log.append(f'{i}번 그림 {L:.1f}초 → {min_len + 0.05:.2f}초'); i += 1; continue
        lim_b = src_dur if src_dur else b + need
        if nxt is not None and same(nxt) and _span(nxt)[0] == kind and _span(nxt)[1] >= b - 0.01: lim_b = min(lim_b, _span(nxt)[1])
        if bounds:
            nb_ = [t for t in bounds if b + 0.05 < t <= b + need + 0.3]
            if nb_: lim_b = min(lim_b, nb_[0] - 0.04)
        nb = min(b + need, lim_b)
        rest = need - (nb - b)
        lim_a = 0.0
        if prv is not None and same(prv) and _span(prv)[0] == kind and _span(prv)[2] <= a + 0.01: lim_a = _span(prv)[2]
        na = max(a - rest, lim_a)
        _put(s, kind, na, nb)
        sb = s.get('subs')
        if isinstance(sb, list) and kind == 'src':   # make_short 구간 자막은 원본 초 — 끝 자막만 새 끝까지
            for u in sb:
                if isinstance(u, list) and len(u) > 1 and abs(float(u[1]) - b) < 0.15: u[1] = round(nb, 2)
        L2 = (nb - na) / sp
        log.append(f'{i}번 {L:.1f}초 → {L2:.1f}초({a:.2f}~{b:.2f} → {na:.2f}~{nb:.2f})' + ('' if L2 >= min_len - 0.05 else ' 모자람: 이웃 컷이 막음'))
        i += 1
    return e, log


# ---------- 끝 말 잘림 ----------
def vocal_rms(wav, a, b):
    r = sh('ffmpeg', '-hide_banner', '-ss', f'{max(a, 0):.3f}', '-to', f'{b:.3f}', '-i', wav, '-af', 'astats=measure_overall=RMS_level:measure_perchannel=none', '-f', 'null', '-')
    m = re.findall(r'RMS level dB: (-?[\d.]+|-inf)', r.stderr)
    return float(m[-1]) if m and m[-1] != '-inf' else -120.0


def extend_end_to_silence(e, max_add=3.0, step=0.05, db=-35.0, hold=0.2):
    """마지막 컷 끝이 말 한가운데면 목소리(demucs vocals)가 hold초 이상 db 아래로 내려가는 곳 +0.1초까지 늘린다. (바꾼 내용 or None)."""
    import req_checks as rq, speech_snap as sp
    src, C = sp.cuts(e)
    if not src or not C: return None
    full = src if os.path.isabs(src) else os.path.join(REPO, src)
    if not os.path.exists(full): return None
    last = C[-1]
    wav, off = rq.vocals_near(full, last.b)
    t = last.b - off
    if not (rq.vocal_rms(wav, t - .15, t) > db and rq.vocal_rms(wav, t, t + .15) > db): return None
    x = t
    while x < t + max_add:
        if vocal_rms(wav, x, x + hold) <= db:
            nb = round(x + off + 0.1, 2)
            old = last.b
            last.put(last.a, nb)
            return f'마지막 컷 끝 {old:.2f} → {nb:.2f}초(목소리가 멎는 곳)'
        x += step
    return f'마지막 컷 {last.b:.2f}초 뒤 {max_add}초 안에 말이 안 끝남 — 손으로 옮겨야 함'


def ensure_segments(path, write=True):
    """렌더러가 speech_snap 전에 부른다: 짧은 컷 정리 → 끝 말 잘림 정리. 바꾼 게 있으면 편 JSON에 쓴다."""
    e = json.load(open(path))
    if e.get('std_fix') is False: return []
    src = next((e[k] for k in ('source', 'src', 'src_file') if isinstance(e.get(k), str)), None)
    full = (src if os.path.isabs(src) else os.path.join(REPO, src)) if src else None
    sd = dur(full) if full and os.path.exists(full) else None
    bounds = None
    if full and os.path.exists(full):   # 12/10 husky: 경계 없이 늘리면 원본 다음 장면 0.5초 조각이 새어 들어옴 → 짧은 컷 근처 원본 장면 경계를 넘겨 준다
        _, S0 = _segs(e); W = []
        for s in S0:
            k, a, b = _span(s)
            if k in ('src', 'ab') and (b - a) / float(s.get('speed') or 1.0) < SEG_MIN - 0.05: W.append((max(0, a - 2.5), b + 2.5))
        if W:
            try: bounds = sorted({t for a, b in W for t in scene_bounds(full, a, b)})
            except Exception: bounds = None
    e, log = fix_short_segments(e, sd, bounds)
    try:
        r = extend_end_to_silence(e)
        if r: log.append(r)
    except Exception as x:
        log.append(f'끝 말 확인 못 함({type(x).__name__})')
    if log and write:
        json.dump(e, open(path, 'w'), ensure_ascii=False, indent=1)
    for l in log: print('std_av:', l)
    return log


# ---------- 출력 형식 ----------
def atoms(p):
    out = []
    with open(p, 'rb') as f:
        while True:
            h = f.read(8)
            if len(h) < 8: break
            n, t = struct.unpack('>I4s', h)
            if n == 1: n = struct.unpack('>Q', f.read(8))[0]; f.seek(n - 16, 1)
            elif n == 0: out.append(t.decode('latin1')); break
            else: f.seek(n - 8, 1)
            out.append(t.decode('latin1'))
    return out


def output_check(p):
    """유튜브 권장 업로드 형식 확인. 문제 목록(비면 통과)."""
    bad = []
    A = atoms(p)
    if 'moov' in A and 'mdat' in A and A.index('moov') > A.index('mdat'): bad.append('moov가 mdat 뒤(+faststart 아님)')
    j = json.loads(sh('ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                      'stream=pix_fmt,color_primaries,color_transfer,color_space,r_frame_rate,avg_frame_rate', '-of', 'json', p).stdout or '{}')
    v = (j.get('streams') or [{}])[0]
    if v.get('pix_fmt') != 'yuv420p': bad.append(f"pix_fmt {v.get('pix_fmt')}(yuv420p 아님)")
    for k in ('color_primaries', 'color_transfer', 'color_space'):
        if v.get(k) != 'bt709': bad.append(f'{k} {v.get(k)}(bt709 태그 없음)')
    fr = lambda s: (lambda a, b: float(a) / float(b) if float(b) else 0)(*str(s or '0/1').split('/'))
    if abs(fr(v.get('r_frame_rate')) - fr(v.get('avg_frame_rate'))) > 0.05: bad.append(f"가변 프레임(r {v.get('r_frame_rate')} ≠ avg {v.get('avg_frame_rate')})")
    return bad


def retag(p):
    """영상 다시 인코딩 없이 BT.709 태그·faststart만 붙인다(h264_metadata 비트스트림 필터)."""
    tmp = p + '.tag.mp4'
    sh('ffmpeg', '-y', '-hide_banner', '-i', p, '-map', '0', '-c', 'copy',
       '-bsf:v', 'h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0',
       '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', tmp, check=True)
    os.replace(tmp, p)


def finalize(p, I=LN_I, TP=LN_TP):
    """렌더 끝에 부른다: 2-pass 음량 → 형식 태그 → 확인. 결과 사전."""
    rec = loudnorm_2pass(p, p, I, TP)
    if output_check(p): retag(p)
    rec['format'] = output_check(p)
    if abs(rec['after']['I'] - I) > 1: rec['format'].append(f"음량 {rec['after']['I']:.1f} LUFS가 목표 {I}±1 밖(피크 제한 3번으로도 linear 못 함)")   # 리뷰 12/11: 결과 I를 안 보던 것
    print(f"std_av: 음량 {rec['before']['I']:.1f} → {rec['after']['I']:.1f} LUFS, 피크 {rec['after']['TP']:.1f} dBTP, 형식 {'OK' if not rec['format'] else rec['format']}")
    return rec


# ---------- 측정 ----------
def detect(p, kind):
    """blackdetect·freezedetect·silencedetect 합계 초."""
    if kind == 'black': vf, rx = ['-vf', 'blackdetect=d=0.1:pix_th=0.10', '-an'], r'black_duration:\s*([\d.]+)'
    elif kind == 'freeze': vf, rx = ['-vf', 'freezedetect=n=0.003:d=0.5', '-an'], r'freeze_duration:\s*([\d.]+)'
    else: vf, rx = ['-af', 'silencedetect=n=-50dB:d=0.5', '-vn'], r'silence_duration:\s*([\d.]+)'
    r = sh('ffmpeg', '-hide_banner', '-nostats', '-i', p, *vf, '-f', 'null', '-')
    tot = sum(float(x) for x in re.findall(rx, r.stderr))
    if kind != 'black':   # 파일 끝까지 이어진 멈춤·무음은 _end/_duration 줄이 안 나온다(끝에 멈춘 화면을 놓치지 않게)
        st = [float(x) for x in re.findall(kind + r'_start:\s*(-?[\d.]+)', r.stderr)]
        en = re.findall(kind + r'_end:\s*(-?[\d.]+)', r.stderr)
        if len(st) > len(en): tot += max(0.0, dur(p) - st[-1])
    return round(tot, 2)


def shots(p, th=10):
    T = [0.0] + scdet(p, th=th) + [dur(p)]
    L = [round(b - a, 2) for a, b in zip(T, T[1:]) if b - a > 0.04]
    return {'n': len(L), 'min': min(L) if L else 0, 'under2': sum(1 for x in L if x < 2.0)}


def similarity(a, b):
    """SSIM(All)·VMAF(평균). 두 판 길이가 달라도 짧은 쪽까지. 540x960으로 맞춰 잰다."""
    pre = '[0:v]scale=540:960,setsar=1,fps=30[x];[1:v]scale=540:960,setsar=1,fps=30[y];'
    r = sh('ffmpeg', '-hide_banner', '-nostats', '-i', a, '-i', b, '-lavfi', pre + '[x][y]ssim', '-shortest', '-f', 'null', '-')
    s = re.search(r'All:([\d.]+)', r.stderr)
    r2 = sh('ffmpeg', '-hide_banner', '-nostats', '-i', a, '-i', b, '-lavfi', pre + '[x][y]libvmaf=n_threads=8:n_subsample=5', '-shortest', '-f', 'null', '-')
    v = re.search(r'VMAF score:\s*([\d.]+)', r2.stderr)
    return {'ssim': float(s.group(1)) if s else None, 'vmaf': float(v.group(1)) if v else None}


def measure(p):
    m = {'dur': round(dur(p), 2)}
    m.update({'lufs': None, 'tp': None})
    try:
        x = ebur128(p); m['lufs'], m['tp'] = x['I'], x['TP']
    except Exception: pass
    m.update(shots(p))
    m['black_s'] = detect(p, 'black'); m['freeze_s'] = detect(p, 'freeze'); m['silence_s'] = detect(p, 'silence')
    m['format'] = output_check(p)
    return m


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: sys.exit('사용: std_av.py measure <mp4> | finalize <mp4> | fix <편.json> | check <mp4>')
    if a[0] == 'measure': print(json.dumps(measure(a[1]), ensure_ascii=False))
    elif a[0] == 'finalize': print(json.dumps(finalize(a[1]), ensure_ascii=False))
    elif a[0] == 'fix': ensure_segments(a[1])
    elif a[0] == 'check':
        b = output_check(a[1]); print('OK' if not b else 'FAIL ' + '; '.join(b)); sys.exit(1 if b else 0)
