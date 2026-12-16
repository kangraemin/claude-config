#!/usr/bin/env python3
"""사이트 수정 요청 29건(사용자 12/08~12/09, 원문: references/fix-requests-1209.md)을 기계로 재는 검사 모음. gate.py check()가 부른다.
각 함수는 실패면 한 줄 이유(str), 통과면 None. 영상(픽셀·소리)을 재는 검사는 렌더러와 상관없이 mp4로 잰다.
  python3 req_checks.py <mp4> [--ep 편.json]   이 파일의 검사만 돌려 본다(사이트에서 받은 옛 판 영상에도 쓴다)
"""
import json, os, re, subprocess, sys, tempfile, glob
import numpy as np

D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
REPO = '/Users/ram/programming/vibecoding/쇼츠'
W, H = 1080, 1920
OCR_LANGS = {'ko': 'ko-KR,en-US', 'en': 'en-US', 'ja': 'ja-JP,en-US', 'es': 'es-ES,en-US'}


def run(*c): return subprocess.run(c, capture_output=True, text=True)


def dur(v):
    try: return float(run('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', v).stdout)
    except ValueError: return 0.0


def num(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d


def lang_of(e, name=''):
    l = (e or {}).get('lang')
    if l: return l
    import gate
    c = gate.channel(name) if name else None
    return c[1] if c else 'ko'


def grab(v, times, d):
    """times(초)마다 프레임 png. [(t, 경로)] — 12/10 여러 장을 동시에 뽑는다(-ss를 -i 앞에 둔 빠른 탐색 그대로라 같은 프레임)."""
    import gate, framegrab
    # 12/10 영상 한 번 디코드로 전부(framegrab.py, 같은 프레임) — 안 되면 아래 예전 방식
    ts = [f'{max(t, 0):.3f}' for t in times]; u = sorted(set(ts), key=float)
    if len({float(x) for x in u}) == len(u):
        tmp = [f'{d}/u{j:04d}.png' for j in range(len(u))]
        try: ok = framegrab.files(v, u, tmp)
        except Exception: ok = False
        if ok:
            m = dict(zip(u, tmp)); out = []
            for i, (t, s) in enumerate(zip(times, ts)):
                f = f'{d}/g{i:04d}.png'; os.replace(m[s], f) if ts.count(s) == 1 else __import__('shutil').copyfile(m[s], f); out.append((t, f))
            return out
    def one(it):
        i, t = it; f = f'{d}/g{i:04d}.png'
        run('ffmpeg', '-v', 'error', '-nostdin', '-y', *gate.FF_THREADS, '-ss', f'{max(t, 0):.3f}', '-i', v, '-frames:v', '1', f)
        return (t, f) if os.path.exists(f) else None
    return [x for x in gate.pmap(one, list(enumerate(times))) if x]


def ocr(files, lang='ko', h=H):
    """{경로: [[글, 신뢰도, x0, y0, x1, y1](픽셀, 위가 0)]}"""
    if not files: return {}
    files = list(files); r = {}
    # 한 번에 너무 많이 넘기면 Vision이 말없이 죽는다(12/09 2x-dance 120장) → fastvision이 10장씩 나눠 동시에 돌리고 그림 내용 기준으로 캐시(12/10)
    import fastvision
    o = fastvision.run('ocr_ko.py', files, env=dict(os.environ, OCR_LANGS=OCR_LANGS.get(lang, 'ko-KR,en-US')), retries=1)
    if o.returncode: raise RuntimeError('OCR 실행 실패: ' + (o.stderr or o.stdout)[-160:])
    r.update(json.loads(o.stdout))
    return {f: [[t, c, x * W, (1 - y - bh) * h, (x + w) * W, (1 - y) * h] for t, c, x, y, w, bh in v] for f, v in r.items()}


def cues_for(v):
    """렌더 기록(cues.json)이 이 mp4 것일 때만(길이 0.3초 안) 쓴다. 사이트에서 받은 옛 판에는 None."""
    p = os.path.splitext(v)[0] + '.cues.json'
    try: c = json.load(open(p))
    except Exception: return None
    return c if abs(num(c.get('total')) - dur(v)) < .3 else None


def segs_of(e):
    return [s for s in ((e or {}).get('segments') or (e or {}).get('segs') or []) if isinstance(s, dict)]


def sub_items(s):
    """구간 자막을 (시작초, 글, 스타일)로. 목록형 [a, b, 글, 스타일, …]과 사전형 {'t'|'a'|'start', 'text', 'style'} 둘 다 읽는다(12/10 검토: 사전형을 건너뛰어 거짓 통과)."""
    out = []
    for x in (s.get('subs') or []):
        if isinstance(x, (list, tuple)) and len(x) > 2:
            st = x[3] if len(x) > 3 else None
            if isinstance(st, dict): st = st.get('style')   # [a, b, 글, {'style': 'line'}] 꼴(12/10 bp-roast 53: 대사 줄을 못 읽어 상황 줄 검사가 거짓 통과)
            out.append((num(x[0]), str(x[2]), st if isinstance(st, str) else None))
        elif isinstance(x, dict) and (x.get('text') or x.get('t_text') or x.get('line')):
            t = x.get('t', x.get('a', x.get('start', x.get('t0', 0))))
            out.append((num(t[0] if isinstance(t, (list, tuple)) else t), str(x.get('text') or x.get('t_text') or x.get('line')), x.get('style')))
    return out


def all_sub_texts(e):
    """편 전체 자막 글(구간 자막 + 편 맨 위 subs). 목록형·사전형 모두."""
    T = [t for s in segs_of(e) for _, t, _ in sub_items(s)]
    T += [t for _, t, _ in sub_items({'subs': (e or {}).get('subs') if isinstance((e or {}).get('subs'), list) else []})]
    return T


def seg_len(s):
    if s.get('src'):
        a, b = s['src'][:2]; return (float(b) - float(a)) / float(s.get('speed') or 1.0)
    if s.get('a') is not None and s.get('b') is not None: return (float(s['b']) - float(s['a'])) / float(s.get('speed') or 1.0)
    if s.get('out'): return float(s['out'][1]) - float(s['out'][0])
    return None


def is_rank(e):
    import gate
    return gate.rank_ep(e or {})[0]


def video_rect(v):
    """움직이는 줄로 찾은 영상 칸 [위, 아래](픽셀)."""
    import gate
    y0, y1 = gate.video_rows(gate.frames(v))
    return y0 * 4, y1 * 4


# ---------- 22·24·26·33 순위 숫자·목록은 영상 위 왼쪽 위에 얹는다, 영상이 화면 반만 보이면 실패 ----------
# 12/11 메인 결정: 순위 편 70% 한 줄 실패선은 춤 편 people_cut(원본 폭)과 서로 막아 2x-dance·bts-games·puppy가 어느 판으로도 못 지나갔다.
# SKILL.md 영상 크기 표(실패 40%, 목표 60%, 연예인 순위 75%는 '목표')에 맞춰 장면 종류별 실패선으로 바꿨다(scene_height_fail). 검사 완화가 아니라 두 규칙의 모순 해소다.
RANK_VIDEO_MIN = .70     # 옛 값(기록용). 실패선은 SCENE_MIN이 정한다
RANK_BOX_X1 = .62        # 목록 오른쪽 끝 ≤ 화면 62%(왼쪽)
RANK_BOX_X0 = .20        # 목록 왼쪽 끝 ≤ 화면 20%
RANK_BOX_TOP = .45       # 목록 위 끝 ≤ 영상 칸 위에서 45%(영상 위쪽)


def rank_boxes_from_cues(c):
    return [(o['a'], o['b'], o['boxes']) for o in (c or {}).get('overlays') or [] if o.get('kind') == 'rank_list' and o.get('boxes')]


def rank_boxes_from_ocr(v, e, lang):
    """옛 판(cues 없음): 1/4·1/2·3/4 지점 프레임을 OCR해 순위 이름표 글자 상자를 찾는다."""
    labels = [str(x) for x in ((e.get('rank') or {}).get('labels') or [])] if isinstance(e.get('rank'), dict) else []
    keys = [re.sub(r'\s+', '', x).lower()[:5] for x in labels if len(x.strip()) >= 2]
    if not keys: return []
    d0 = dur(v); out = []
    with tempfile.TemporaryDirectory() as d:
        fr = grab(v, [d0 * k for k in (.25, .5, .75)], d)
        res = ocr([f for _, f in fr], lang)
        for t, f in fr:
            bx = [r for r in res.get(f, []) if any(k and k in re.sub(r'\s+', '', r[0]).lower() for k in keys)]
            if len(bx) >= 2: out.append((t, t, [[int(r[2]), int(r[3]), int(r[4]), int(r[5])] for r in bx]))
    return out


def rank_overlay_fail(v, e, name=''):
    """사용자 12/09 22 "숫자위치개씨발왜저기임 왼쪽위에하라고", 24 "왜 영상이 반밖에안보이노 영상이랑 순위랑 겹쳐있어야지",
    26 "숫자가 왜 영상위에없고 영상의 위에있어 영상을 위에 글자를얹도록해", 33 "숫자 텍스트 순위 텍스트 왼쪽위로올려".
    순위 편: 영상 칸 높이는 scene_height_fail(춤 45%·말 60%)이 보고, 여기서는 순위 목록(숫자·이름표)은 영상 칸 안 왼쪽 위에 얹는다(제목 띠·영상 밖·아래·오른쪽 금지)."""
    if not is_rank(e): return None
    y0, y1 = video_rect(v)
    if y1 - y0 < 40: return None
    c = cues_for(v)
    B = rank_boxes_from_cues(c) if c else rank_boxes_from_ocr(v, e, lang_of(e, name))
    if not B: return None if c is not None and not c.get('rank_labels') else ('순위 목록 글자를 화면에서 못 찾음 — 순위 편은 첫 순위부터 1위 끝까지 왼쪽 위에 목록을 얹는다' if c is None else None)
    vh = y1 - y0
    for a, b, boxes in B:
        X0 = min(x[0] for x in boxes); X1 = max(x[2] for x in boxes); Y0 = min(x[1] for x in boxes); Y1 = max(x[3] for x in boxes)
        where = f'{a:.1f}~{b:.1f}초 목록 x {X0}~{X1}, y {Y0}~{Y1}(영상 칸 y {y0}~{y1})'
        if Y0 < y0 - 10: return f'순위 목록이 영상 칸 밖 위(제목 띠)에 있음: {where} — 영상 위에 글자를 얹는다(사용자 12/09 "영상의 위에있어 영상을 위에 글자를얹도록해")'
        if Y1 > y1 + 10: return f'순위 목록이 영상 칸 밖 아래에 있음: {where}'
        if Y0 > y0 + RANK_BOX_TOP * vh: return f'순위 목록이 영상 아래쪽에 있음: {where} — 왼쪽 위로(사용자 12/09 "왼쪽위로올려")'
        if X0 > RANK_BOX_X0 * W or X1 > RANK_BOX_X1 * W: return f'순위 목록이 왼쪽이 아님: {where} — 왼쪽 위에(사용자 12/09 "왼쪽위에하라고")'


# ---------- 7·30·31 출처 줄은 클립이 바뀔 때마다 그 클립 출처로, 제때 ----------
PAREN = re.compile(r'\([^)]*\)|（[^）]*）')
MULTI = re.compile(r'\+\s*\d+\s*(more)?|외\s*\d+\s*명|ほか\s*\d+|他\s*\d+|,|、|see description|설명란', re.I)


def n_sources(e):
    """원본 클립 수: 구간 source·credit 종류, 위 credit의 '+N more'·'외 N명'·쉼표 이름 수 중 큰 값."""
    S = segs_of(e)
    a = len({s.get('source') for s in S if s.get('source')})
    b = len({s.get('credit') for s in S if s.get('credit')})
    c = str(e.get('credit') or '')
    m = re.search(r'\+\s*(\d+)|외\s*(\d+)|ほか\s*(\d+)|他\s*(\d+)', c)
    k = (int(next(x for x in m.groups() if x)) + 1) if m else 0
    k = max(k, len([x for x in re.split(r'[,、]', c) if x.strip()]) if re.search(r'[,、]', c) else 1)
    return max(a, b, k, 1)


def credit_switch_json_fail(e):
    """사용자 12/08 7 "출처 각 1,2,3,4,5 바뀔때마다 출처텍스트 바뀌게해", 12/09 30 "Source 적을때 영상바뀔때마다 바꾸라고", 31 "출처가 제때 바뀌지도않고".
    원본이 둘 이상인 편: 모든 구간에 그 구간 원본 하나만 적은 credit이 있어야 한다('+4 more'·'외 3명'·쉼표 묶음 금지)."""
    n = n_sources(e)
    if n < 2: return None
    S = segs_of(e)
    if not S: return f'원본 {n}개인데 구간 목록이 없어 구간별 출처를 못 바꿈'
    miss = [i for i, s in enumerate(S) if not s.get('credit') and not s.get('img') and not s.get('card')]
    if miss: return f'원본 {n}개 편인데 구간 {miss[:6]}에 출처(credit)가 없음 — 클립이 바뀔 때마다 그 클립 출처 한 줄로(사용자 12/09 "영상바뀔때마다 바꾸라고")'
    bad = [s['credit'] for s in S if s.get('credit') and MULTI.search(PAREN.sub('', str(s['credit'])))]
    if bad: return f'구간 출처에 여러 원본을 묶어 적음: "{bad[0][:40]}" — 그 구간 원본 하나만'


def credit_hits(res):
    return [r for r in res if re.search(r'(source|fuente)\s*[:：]|원본[^:：]{0,6}[:：]|元動画|출처[^:：]{0,6}[:：]', r[0], re.I)]   # "원본 틱톡:moximoments"(cm6)도


def credit_screen_fail(v, e, name=''):
    """출처 줄을 화면에서 0.5초마다 읽어 (1) 위치는 제목 밑(화면 위 35% 안, 사용자 12/08 11 "원본 텍스트를 위에두라고")
    (2) 여러 원본을 한 줄에 묶지 않고 (3) 원본이 둘 이상이면 클립 경계(장면 전환)에서 ±0.6초 안에 바뀌는지 잰다."""
    if not e or not (e.get('credit') or any(s.get('credit') for s in segs_of(e))): return None
    lang = lang_of(e, name); d0 = dur(v); n = n_sources(e)
    step = .5
    with tempfile.TemporaryDirectory() as d:
        r = run('ffmpeg', '-v', 'error', '-y', '-i', v, '-vf', f'fps={1 / step},crop={W}:{int(H * .5)}:0:0', d + '/c_%04d.png')
        fs = sorted(glob.glob(d + '/c_*.png'))
        if not fs: return None
        res = ocr(fs, lang, h=int(H * .5))   # 위 절반만 잘라 읽으므로 세로 좌표도 그 높이로
    seq = []
    for i, f in enumerate(fs):
        h = credit_hits(res.get(f, []))
        txt = h[0][0].strip() if h else None
        if txt and not re.search(r'[@\w]{3,}', re.sub(r'^\W*(元動画|原本|원본|Source|Fuente)\W*', '', txt, flags=re.I)): txt = None   # 12/10 babyjp: OCR이 출처 줄을 '元動画：'와 계정 이름 두 조각으로 나눠 읽어 같은 출처가 '바뀐' 걸로 잡힘 → 라벨만 읽힌 장은 못 읽은 장으로
        seq.append((round(i * step + step / 2, 2), txt, h[0][3] if h else None))
    seen = [x for x in seq if x[1]]
    if not seen: return '화면에서 출처 줄(원본:/Source:/元動画)을 못 찾음 — 제목 밑에 원본 채널 이름 한 줄(사용자 12/08)'
    low = [x for x in seen if x[2] > .35 * H]
    if len(low) > len(seen) // 2: return f'출처 줄이 화면 위쪽(제목 밑)이 아님: y {int(low[0][2])}px — 제목 바로 아래로(사용자 12/08 "원본 텍스트를 위에두라고")'
    multi = [x for x in seen if MULTI.search(PAREN.sub('', x[1]))]
    if n >= 2 and multi: return f'{multi[0][0]}초 출처 줄에 여러 원본을 묶음: "{multi[0][1][:40]}" — 클립마다 그 원본 하나(사용자 12/09 "Source 적을때 영상바뀔때마다 바꾸라고")'
    if n < 2: return None
    norm = lambda s: re.sub(r'[^\w@.]|_', '', s.lower().replace('＠', '@')).translate(str.maketrans('1i|0q', 'llxog'.replace('x', 'l')))   # 12/09 babyjp: OCR이 '@frodo_07'의 밑줄을 가끔 공백으로 읽어 출처가 바뀐 걸로 잡힘 → 밑줄·공백은 같게. 12/10: '@efzyu1bis5'의 1을 l·i로 번갈아 읽음 → OCR이 헷갈리는 1·l·i·|, 0·o는 같게(다른 계정으로 바뀌는 건 그대로 잡힘). 12/10 jpprank: '@shaqironeal'을 '＠shagironeal'로 읽음 → q·g, 전각 ＠도 같게
    chg = [seq[i][0] - step / 2 for i in range(1, len(seq)) if seq[i][1] and seq[i - 1][1] and norm(seq[i][1]) != norm(seq[i - 1][1])]
    kinds = {norm(x[1]) for x in seen}
    if len(kinds) < 2: return f'원본이 {n}개인데 출처 줄이 영상 내내 "{seen[0][1][:30]}" 하나 — 클립이 바뀔 때마다 그 클립 출처로(사용자 12/08 "바뀔때마다 출처텍스트 바뀌게해")'
    cuts = scene_cuts(v)
    late = [t for t in chg if not any(abs(t - c) <= .6 for c in cuts)]
    if late: return f'출처 줄이 클립 경계가 아닌 {late[0]:.1f}초에 바뀜(장면 전환과 0.6초 넘게 어긋남) — 클립이 바뀌는 그 순간에(사용자 12/09 "출처가 제때 바뀌지도않고")'


def scene_cuts(v, th=.3):
    r = run('ffmpeg', '-nostats', '-i', v, '-vf', f"select='gt(scene,{th})',showinfo", '-an', '-f', 'null', '-')
    return [float(x) for x in re.findall(r'pts_time:([\d.]+)', r.stderr)]


# ---------- 16·21 순위 하나하나가 너무 짧음 ----------
RANK_MIN = 7.0        # 한 순위 화면 시간 하한(초). iu20 12/09 00:18판(05ca031) 5위 6.4초에 "5위나 이런게 너무짧고"
RANK_MIN_TALK = 12.0  # 말(대사 자막)로 웃기는 순위 편. iu20 01:34판(133409b) 순위당 10.2~15.5초에도 "문장이 끝까지안가자나 / 하나하나가 너무짧아"
TALK_SHARE = .4       # 자막 중 따옴표 대사 비율이 이 이상이면 말 편


def rank_len_fail(e):
    """사용자 12/09 16 "5위나 이런게 너무짧고 각 순위마다 보여주는게 너무짧아", 21 "하나하나가 너무짧아"."""
    if not is_rank(e): return None
    S = [s for s in segs_of(e) if s.get('rank') is not None]
    tot = {}
    for s in S:
        L = seg_len(s)
        if L is not None: tot[s['rank']] = tot.get(s['rank'], 0) + L
    subs = [t for s in S for _, t, _ in sub_items(s)]
    talk = len(subs) >= 4 and sum(x.strip()[:1] in '"“\'「『' for x in subs) / len(subs) >= TALK_SHARE
    lim = RANK_MIN_TALK if talk else RANK_MIN
    short = {r: round(t, 1) for r, t in tot.items() if t < lim}
    if short: return f'순위별 화면 시간 {short}초 — 한 순위 {lim:g}초 이상{"(대사로 웃기는 편)" if talk else ""}(사용자 12/09 "각 순위마다 보여주는게 너무짧아", "하나하나가 너무짧아")'


# ---------- 14·20 끝까지 안 나오고 끊김 ----------
def pcm(v, sr=16000):
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', v, '-vn', '-ac', '1', '-ar', str(sr), '-f', 's16le', '-'], capture_output=True).stdout
    return np.frombuffer(b, np.int16).astype(float) / 32768


def abrupt_end_fail(v, e=None):
    """사용자 12/09 14 "끝까지안나오자나", 20 "또 끝에끊겨". 마지막 0.3초 소리가 영상 전체 말소리 중간값의 60% 이상이면 말·소리 한가운데서 끊긴 것.
    끝 카드(end_card)·페이드(end_fade)가 있으면 그 앞 0.3초를 본다."""
    x = pcm(v); sr = 16000
    if len(x) < sr * 3: return None
    w = sr // 10; n = len(x) // w
    rms = np.sqrt((x[:n * w].reshape(n, w) ** 2).mean(1))
    loud = rms[rms > 10 ** (-45 / 20)]
    if len(loud) < 10: return None
    med = np.median(loud)
    end = len(x)
    ec = (e or {}).get('end_card')
    if (e or {}).get('end_fade') or ec:
        c = cues_for(v)
        if c and c.get('end_card'): end = int(float(c['end_card'][0]) * sr)
        else: return None
    tail = x[max(end - int(.3 * sr), 0):end]
    t = np.sqrt((tail ** 2).mean()) if len(tail) else 0
    if t >= .6 * med: return f'끝 0.3초 소리가 말소리 중간값의 {t / med:.0%} — 말·장면 한가운데서 끊김. 문장·동작이 끝나는 곳까지 늘리거나 끝을 내려가는 소리에서 자른다(사용자 12/09 "끝까지안나오자나", "끝에끊겨")'


# ---------- 8·25 거슬리는·근본 없는 효과음, 17·25 싫다고 한 배경음악 ----------
SFX_BANNED = {'scratch': '사용자 12/08 cm6 "지퍼지지직 소리 존나듣기싫음"', 'zip': '사용자 12/08 cm6 "지퍼지지직 소리 존나듣기싫음"',
              'refboing': '사용자 12/10 cm1 49 "중간에 이이이이익 하는 지퍼올리는소리같은거 좆같애"(780→3500Hz로 치솟는 소리)',
              'refsnicker': '사용자 12/10 cm1 49 "맨끝에 웃는소리 … 없애버려"'}
SFX_BANNED_RE = re.compile(r'laugh|giggle|snicker|chuckle|zip|riser|glide|boing', re.I)   # 12/10 36 husky "맨끝에 웃는소리 극혐", 49 cm1 "웃는소리랑 이이이익 지퍼" — 이름이 달라도 같은 가족 전부
CARTOON = re.compile(r'pop|boing|whistle|bloop|bubble|chomp|crunch|slide|snicker|honk|squeak|cartoon|scratch|zip', re.I)
BGM_BANNED = {'qkthr': '사용자 12/09 cm6 "브금도 저거말고 jack stauer 그걸로넣어"', 'dreamer': '사용자 12/09 shelter "앞으로 저 배경음쓰지마 개노잼이니까"'}
TOUCHING = re.compile(r'감동|뭉클|눈물|재회|입양|보호소|구조|이별|comfort|reunion|rescue|shelter|泣|感動|再会')


# 사용자가 편(포맷)에 콕 집은 곡. 다른 곡으로 바꾸면 실패(12/10 skillopt: cm6이 12/10 15:00 Scheming Weasel로 바뀌어 17 재발)
BGM_WANT = [(re.compile(r'^cm6-'), re.compile(r'buttercup|stauber', re.I), '사용자 12/09 17 cm6 "브금도 저거말고 jack stauer 그걸로넣어"(Jack Stauber - Buttercup)')]


# 사용자가 그 편에서 배경음악을 빼라고 한 편. 다시 넣으면 실패(12/10 skillopt: 46 "bgm빼버려" 뒤 다시 만든 판에 감동곡이 다시 들어감)
BGM_NONE = [(re.compile(r'^mwobom-rescue-top5$'), '사용자 12/10 46 mwobom-rescue "bgm빼버려 중간중간에 bgm이있네"')]


def bgm_want_fail(e, name=''):
    bg = (e or {}).get('bgm')
    if isinstance(bg, dict): bg = bg.get('file') or bg.get('path')
    for pat, why in BGM_NONE:
        if pat.search(name or '') and bg:
            return f'배경음악 {os.path.basename(str(bg))} — 이 편은 배경음악을 빼라고 함({why})'
    for pat, want, why in BGM_WANT:
        if pat.search(name or '') and not want.search(' '.join([str(bg or ''), str((e or {}).get('bgm_credit') or '')])):
            return f'배경음악 {os.path.basename(str(bg or "없음"))} — 사용자가 고른 곡이 아님({why})'


def used_sfx(e, c):
    names = []
    for s in segs_of(e):
        for x in s.get('sfx') or []:
            names.append(str(x[0] if isinstance(x, (list, tuple)) else (x.get('name') or x.get('file')) if isinstance(x, dict) else x))
    tr = e.get('transition') or {}
    if isinstance(tr, dict) and tr.get('sfx'): names.append(str(tr['sfx']))
    # 12/10 검토: 그림 컷 효과음 draw_hit("boing_0@0.05")·편 맨 위 sfx·끝 카드 sfx도 읽는다(안 읽으면 금지음이 새어 나감)
    for holder in [e] + segs_of(e):
        dh = holder.get('draw_hit')
        if dh: names += [str(x) for x in (dh if isinstance(dh, list) else [dh])]
    top = e.get('sfx')
    if isinstance(top, str): names.append(top)
    elif isinstance(top, list):
        for x in top: names.append(str(x[0] if isinstance(x, (list, tuple)) else (x.get('name') or x.get('file')) if isinstance(x, dict) else x))
    ec = e.get('end_card')
    if isinstance(ec, dict) and ec.get('sfx'): names.append(str(ec['sfx']))
    for x in (c or {}).get('sfx') or []:
        names.append(str(x.get('name') or '') + ' ' + os.path.basename(str(x.get('file') or '')))
    return names


def sfx_fail(e, c=None):
    """12/08 8 cm6 "지퍼지지직 소리 존나듣기싫음"(scratch_0) → 금지. 12/09 25 mwobom-shelter "개 좆노근본 효과음은어디서갖고온거임"(감동 편에 만화 팝 효과음) →
    감동·구조·재회 편(요즘 뭐봄·제목·bgm_why)에는 만화 효과음(팝·띠용·휘슬·뽁)을 쓰지 않는다."""
    bg = e.get('bgm'); bg = (bg.get('file') or bg.get('path') or '') if isinstance(bg, dict) else str(bg or '')
    for k, why in BGM_BANNED.items():
        if k in os.path.basename(bg).lower(): return f'금지 배경음악 {os.path.basename(bg)} — {why}'
    names = used_sfx(e, c)
    for n in names:
        for k, why in SFX_BANNED.items():
            if k in n.lower(): return f'금지 효과음 {n.strip()[:30]} — {why}'
    for n in names:
        if SFX_BANNED_RE.search(n): return f'금지 효과음 가족 {n.strip()[:30]} — 웃음소리·지퍼·치솟는 소리는 어느 편에도 안 쓴다(사용자 12/10 "맨끝에 웃는소리 극혐", "이이이익 지퍼올리는소리 좆같애"). 효과음은 참고 영상이 같은 순간에 쓴 소리만(ref_sfx_match.py)'
    tone = ' '.join([json.dumps(e.get('title'), ensure_ascii=False), str(e.get('bgm_why') or ''), str(e.get('name') or ''), str(e.get('plan_id') or '')])
    touching = str(e.get('name') or '').startswith(('mb', 'mwobom')) or TOUCHING.search(tone)
    if touching:
        bad = [n for n in names if CARTOON.search(n)]
        if bad: return f'감동 편에 만화 효과음 {bad[0].strip()[:30]} — 감동·구조 편은 효과음 없이 원본 소리와 배경음악만(사용자 12/09 "좆노근본 효과음")'


# ---------- 31 배경음악 깨짐(클리핑·낮은 음질) ----------
def broken_audio_fail(v, e=None):
    """사용자 12/09 31 cm6 "소리도 이상하고 … 배경음악고도뭔가 깨져서들림". 완성본 소리가 꽉 찬 표본(|x|≥0.99) 비율이 0.01%를 넘거나,
    배경음악 파일이 96kbps 미만·32kHz 미만이면 실패."""
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', v, '-vn', '-ac', '2', '-ar', '48000', '-f', 'f32le', '-'], capture_output=True).stdout
    x = np.frombuffer(b, np.float32)
    if len(x) > 48000:
        r = float((np.abs(x) >= .99).mean())
        if r > 1e-4: return f'소리가 꽉 차 깨진 표본 {r:.3%}(0.01% 넘음) — 배경음악·효과음 크기를 줄이거나 limiter로(사용자 12/09 "깨져서들림")'
    bg = (e or {}).get('bgm')
    if isinstance(bg, dict): bg = bg.get('file') or bg.get('path')
    if isinstance(bg, str) and bg:
        p = bg if os.path.isabs(bg) else next((q for q in (os.path.join(REPO, bg), os.path.join(REPO, 'episodes', bg)) if os.path.exists(q)), None)
        if p and os.path.exists(p):
            o = run('ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=bit_rate,sample_rate', '-of', 'json', p).stdout
            try: st = json.loads(o)['streams'][0]
            except Exception: st = {}
            br = int(st.get('bit_rate') or 0); sr = int(st.get('sample_rate') or 0)
            if br and br < 96000: return f'배경음악 파일 {os.path.basename(p)} {br // 1000}kbps(96 미만) — 깨져 들림, 원곡 고음질로'
            if sr and sr < 32000: return f'배경음악 파일 {os.path.basename(p)} {sr}Hz(32k 미만)'


# ---------- 13 원본 음악과 배경음악 겹침 ----------
OVERLAP_MAX = 1.5   # 원본 음악이 깔린 칸 위에 우리 배경음악이 켜진 채 이어지는 최대 초


def _src_path(s, e):
    src = s.get('source') or e.get('source')
    if not isinstance(src, str): return None
    return src if os.path.isabs(src) or os.path.exists(src) else os.path.join(REPO, 'episodes', src)


def _cues_from_ep(e, sm):
    """cues.json이 없을 때 make_short.py 규칙으로 컷 시각과 배경음악 끄기를 다시 만든다.
    make_short: 구간 원본 음악 50% 이상이면 그 구간 끔 → 끈 길이가 전체 절반 이상이면 편 전체 배경음악 없음, 아니면 구간 끄기 취소(전체 켬)."""
    t, cuts, spans, auto_off = 0.0, [], [], 0.0
    for s in segs_of(e):
        if not s.get('src'):
            if (s.get('card') or s.get('still')) and s.get('dur'):   # 카드·사진 끼우기는 길이만 더한다(리뷰 12/11: 여기서 None이면 겹침 검사 전체를 건너뜀)
                t += float(s['dur']); cuts.append(t); continue
            return None
        a, b = map(float, s['src'][:2]); real = (b - a) / float(s.get('speed') or 1.0)
        if 'bgm_off' in s: off = bool(s['bgm_off'])
        elif e.get('auto_bgm_off', True) and not s.get('card') and not s.get('still'):
            p = _src_path(s, e)
            if not p or not os.path.exists(p): return None
            try: off = sm.music_ratio(p, a, b) >= 0.5
            except Exception: return None
        else: off = False
        if off: spans.append((t, t + real)); auto_off += real
        t += real; cuts.append(t)
    if t <= 0: return None
    if e.get('auto_bgm_off', True) and spans:
        if auto_off >= 0.5 * t: return {'has_bgm': False}
        spans = []
    return {'has_bgm': True, 'bgm_off_spans': spans, 'cuts': cuts[:-1]}


def music_overlap_fail(v, e):
    """사용자 12/09 13 tw20 "브금이랑 존나 겹치는 부분이있어". 구간 평균(50%)만 보던 자동 끄기가 구간 안 짧은 원본 노래를 놓쳤다.
    make_short 편: 구간마다 원본 0.5초 칸 음악 여부(source_music.music_mask)를 완성본 시각에 옮겨, 우리 배경음악이 켜진 채 원본 음악 칸이 1.5초 넘게 이어지면 실패."""
    if not e or not e.get('bgm') or e.get('renderer') or not e.get('segments'): return None
    c = cues_for(v)
    import source_music as sm
    if not c:   # 12/10 cues.json 없는 옛 렌더(45·46 mwobom)를 '확인 안 함'으로 넘기던 구멍 — make_short와 같은 방식으로 컷 시각·자동 끄기를 다시 계산(fail-closed)
        c = _cues_from_ep(e, sm)
        if c is None: return '원본 음악 겹침을 못 잼(cues.json 없고 원본·구간 길이로 다시 계산도 못 함) — 최신 make_short.py로 다시 렌더'   # 못 재면 실패
    skipped = []
    if not c.get('has_bgm'): return None
    off = [(float(a), float(b)) for a, b in c.get('bgm_off_spans') or []]
    starts = [0.0] + [float(x) for x in c.get('cuts') or []]
    run_t, worst, at = 0.0, 0.0, None
    for i, s in enumerate(segs_of(e)):
        if i >= len(starts) or not s.get('src') or s.get('card') or s.get('still'): continue
        if float(s.get('orig_vol', e.get('orig_vol', 1.0)) or 0) == 0: continue   # 12/10 원본 소리를 끈 구간은 원본 노래가 안 들려 겹칠 수 없다(via-china-street-test 오탐)
        src = s.get('source') or e.get('source')
        src = src if os.path.isabs(src) else os.path.join(REPO, 'episodes', src) if not os.path.exists(src) else src
        if not os.path.exists(src): skipped.append(i); continue
        try: mask = sm.music_mask(src)
        except Exception: skipped.append(i); continue
        a, b = map(float, s['src'][:2]); sp = float(s.get('speed') or 1.0); t0 = starts[i]
        k0, k1 = int(a / sm.WIN), int(np.ceil(b / sm.WIN))
        for k in range(k0, min(k1, len(mask))):
            t = t0 + (k * sm.WIN - a) / sp
            on = not any(x <= t <= y for x, y in off)
            if mask[k] and on:
                run_t += sm.WIN / sp
                if run_t > worst: worst, at = run_t, t
            else: run_t = 0.0
        run_t = 0.0
    if skipped: return f'원본 음악 겹침을 못 잰 구간 {skipped[:5]}(원본 파일 없음·분석 실패)'
    if worst > OVERLAP_MAX: return f'{at - worst:.1f}~{at:.1f}초 원본 음악 위에 우리 배경음악이 {worst:.1f}초 겹침 — 그 칸은 bgm_off로 끄거나 원본 음악을 살린다(사용자 12/09 "브금이랑 존나 겹치는 부분")'


# ---------- 27 첫머리 쓸데없는 예고 장면 ----------
def preview_any_fail(e, name=''):
    """사용자 12/09 27 mwobom-rescue "첨에 물살에 떠내려가기직전 저건왜붙이는거임 ? 저딴거 앞으로붙이지않도록해".
    순위 편은 gate.rank_preview_fail이 본다. 순위가 아닌 편도 첫머리에 뒤 장면을 미리 붙인 예고(구간 preview·teaser 표시, 또는 첫 구간이 뒤 구간과 같은 원본 같은 초)를 막는다."""
    S = segs_of(e)
    if not S or not (is_rank(e) or name.startswith(('mwobom', 'mb'))): return None   # 따라 만들기(cm)는 참고 쇼츠의 첫 장면 걸기를 따르므로 제외
    for i, s in enumerate(S):
        if any(s.get(k) for k in ('preview', 'teaser', 'hook_preview')): return f'{i}번 구간이 예고(preview) — 첫머리에 뒤 장면을 미리 붙이지 않는다(사용자 12/09 "저딴거 앞으로붙이지않도록해")'
    s0 = S[0]
    key = lambda s: s.get('source') or s.get('scene') or s.get('src_file') or e.get('source') or e.get('src')
    rng = lambda s: (s['src'][:2] if isinstance(s.get('src'), list) else [s.get('a'), s.get('b')])
    a, b = rng(s0)
    if a is None or b is None: return None
    for j, o in enumerate(S[1:], 1):
        oa, ob = rng(o)
        if oa is None or ob is None or key(o) != key(s0): continue
        if min(float(b), float(ob)) - max(float(a), float(oa)) > .3: return f'첫 구간(원본 {a}~{b}초)이 {j}번 구간과 같은 장면 = 첫머리 예고 — 빼고 이야기 시작부터(사용자 12/09 "첨에 … 저건왜붙이는거임")'


# ---------- 12·15 노잼 소재 금지 ----------
BAN_TOPIC = re.compile(r'khaby|jackass|kr-girls|korean\s*girls\s*react|한국\s*(여자|여성)[^\n]{0,12}(반응|리액션)', re.I)


def topic_fail(e, name=''):
    """사용자 12/09 12 via21 khaby "좆노잼이야 이딴거가져오지마", 15 via20 jackass "아씨발이거갖고오지마" (12/08 기획 금지: 한국 여자들이 해외 밈·틱톡 스타에 반응하는 리액션 모음)."""
    t = ' '.join([name, json.dumps(e.get('title'), ensure_ascii=False), str(e.get('plan_id') or ''), json.dumps(e.get('source_urls'), ensure_ascii=False)[:400], str(e.get('format') or '')])
    m = BAN_TOPIC.search(t)
    if m: return f'금지 소재 "{m.group(0)}" — 한국 여자 리액션 모음·khaby·jackass류는 가져오지 않는다(사용자 12/09 "이딴거가져오지마")'


# ---------- 10 놀람민국 첫머리 상황 설명 내레이션 / 5·6·18 웃음배달 따라 만들기 포맷 ----------
def narr_intro_fail(e, name=''):
    """사용자 12/08 10 nm23 "첨에 나래이션으로 잠깐상황설명하는포맷으로가자": 놀람민국(nm) 편은 첫 구간에 상황 설명 내레이션(0.5초 안 시작)."""
    S = segs_of(e)
    if not S: return None
    s0 = S[0]
    n0 = s0.get('narr')
    if isinstance(n0, list) and n0:
        t = str(n0[0].get('text', '') if isinstance(n0[0], dict) else n0[0]).rstrip(' .!~…"\'')
        # 12/16 69 "샀다 로 끝내지말고 … 당황햌ㅅ다는데 ~": 첫 내레이션이 과거형 '~ㅆ다'로 끝나면 이야기가 닫힌다
        if len(t) > 1 and t[-1] == '다' and '가' <= t[-2] <= '힣' and (ord(t[-2]) - 0xAC00) % 28 == 20:
            return f'첫 내레이션이 "{t[-6:]}"로 닫힘 — 뒤가 궁금하게 "~했다는데?"처럼 연다(사용자 12/16 "샀다로 끝내지말고")'
    if not name.startswith('nm'): return None
    if not s0.get('narr'): return '놀람민국 첫 구간에 상황 설명 내레이션(narr) 없음 — 첫머리에 한 줄로 상황을 말해 준다(사용자 12/08 "첨에 나래이션으로 잠깐상황설명")'
    if float(s0.get('narr_at') or 0) > .5: return f'첫 내레이션이 {s0.get("narr_at")}초에 시작 — 0.5초 안에'


def copy_format_fail(e, name=''):
    """웃음배달 따라 만들기 편.
    copy_chiangmai(실제↔선화): 사용자 12/08 5 cm5 "이거 중간중간에 사진넣으라고" → 그림(img) 2장 이상이 앞 40%·뒤 40%에 하나씩.
    cm34_build(내레이션형): 6 cm4 "중간중간에 나래이션있어야할거같음" → 내레이션 3줄 이상, 줄 사이 12초 이하. 18 "맨 끝에 마무리가있엇으면" → 마지막 구간에 마무리 자막·내레이션(closing)."""
    r = str(e.get('renderer') or '')
    S = segs_of(e)
    if 'copy_chiangmai' in r and S:
        idx = [i for i, s in enumerate(S) if s.get('img')]
        if len(idx) < 2: return f'실제↔선화 편에 그림 컷 {len(idx)}장 — 중간중간 2장 이상(사용자 12/08 "중간중간에 사진넣으라고")'
        if idx[0] > .4 * len(S) or idx[-1] < .6 * len(S): return f'그림 컷이 한쪽에 몰림(구간 {idx}/{len(S)}) — 앞쪽·뒤쪽에 고르게'
    if 'cm34_build' in r:
        nr = e.get('narr') or []
        ts = sorted(float(x[0]) for x in nr if isinstance(x, (list, tuple)))
        if len(ts) < 3: return f'내레이션 {len(ts)}줄 — 중간중간 3줄 이상(사용자 12/08 "중간중간에 나래이션있어야할거같음")'
        gap = max(b - a for a, b in zip(ts, ts[1:])) if len(ts) > 1 else 0
        if gap > 12: return f'내레이션 사이 {gap:.1f}초 빔 — 12초 안에 한 줄씩'
        if not e.get('closing'): return '마무리(closing: 끝 장면 마무리 자막·내레이션) 없음 — 맨 끝에 한 줄로 정리(사용자 12/09 "맨 끝에 마무리가있엇으면")'


# ---------- 19 자막이 실제로 보이나 ----------
def sub_visible_fail(v, e, name=''):
    """사용자 12/09 19 tw20 "첨에 5위가 자막이안보임". 렌더 기록의 자막마다 가운데 시각 프레임을 OCR해 그 글자가 화면에 읽히는지 본다(글자 절반 이상 일치).
    렌더 기록(cues.json)이 이 영상 것일 때만."""
    c = cues_for(v)
    if not c: return None
    subs = [s for s in c.get('subs') or [] if len(re.sub(r'\W', '', str(s.get('text') or ''))) >= 2]   # "5위"처럼 두 글자도 본다(12/09 "첨에 5위가 자막이안보임")
    if not subs: return None
    lang = lang_of(e, name)
    with tempfile.TemporaryDirectory() as d:
        fr = grab(v, [(float(s['a']) + float(s['b'])) / 2 for s in subs], d)
        res = ocr([f for _, f in fr], lang)
        miss = []
        for s, (t, f) in zip(subs, fr):
            want = re.sub(r'\W', '', str(s['text'])).lower()
            got = re.sub(r'\W', '', ''.join(r[0] for r in res.get(f, []))).lower()
            hit = sum(1 for ch in set(want) if ch in got) / max(len(set(want)), 1)
            if hit < .5: miss.append((round(t, 1), s['text']))
    if miss: return '자막이 화면에서 안 읽힘: ' + ', '.join(f'{t}초 "{x[:20]}"' for t, x in miss[:3]) + ' — 다른 글자·목록에 덮였거나 너무 짧음(사용자 12/09 "자막이안보임")'


# ===== 12/10 사이트 수정 요청 36~53(references/fix-requests-1210.md) =====
SEG_MIN = 2.0   # 44 janmang "장면 하나 쓸거면, 그장면은 최소 2초는 쓰도록해", 53 bp-roast "왤케 컷단위가 짧아", 36 husky "사진들이 중간에나오는게 너무 짧아"
def seg_min_fail(e):
    """한 장면(구간·사진·그림)은 2초 이상. 흰 번쩍(flash)·정지(freeze)·검은 글자 카드(card)는 뺀다.
    카드·정지는 gate.BREAK_LEN(카드 1.0~2.5초, 정지 0.4~1.0초)이 길이를 본다 — 한 장면 하한과 끊기 길이가 서로 다른 기준으로 부딪히지 않게(12/10 검토)."""
    short = []
    for i, s in enumerate(segs_of(e)):
        if s.get('flash') or s.get('freeze') or s.get('card'): continue
        L = seg_len(s)
        if L is not None and L < SEG_MIN - 0.05: short.append(f'{i}번 {L:.1f}초')
    if short: return f'2초 안 되는 장면 {len(short)}개({", ".join(short[:5])}) — 한 장면은 {SEG_MIN:g}초 이상, 짧은 컷 여러 개 대신 긴 컷 하나(사용자 12/10 "장면 하나 쓸거면 최소 2초", "컷단위가 짧아")'


DANCE = re.compile(r'dance|danc|choreo|춤|댄스|안무|ダンス|踊', re.I)
def is_dance(e, name=''):
    return bool(DANCE.search(name + ' ' + json.dumps(e.get('title'), ensure_ascii=False) + ' ' + str(e.get('topic') or '')))


RANK_MAX_PEOPLE = 4      # 40 2x-dance "top 5 말고 top4정도인데 각각 길이는 늘려", 47 iu20 "top5 말고 top3정도로해서 한에피소드마다 영상길이좀길게"
RANK_MIN_DANCE = 10.0    # 40 "영상하나하나가 너무짧게끊겨서 춤 하나도안보여"
IDOL = re.compile(r'\bidols?\b|k-?pop|아이돌|케이팝|idol unscripted|\bbts\b|방탄|blackpink|블랙핑크|\btwice\b|트와이스|aespa|에스파|newjeans|뉴진스|seventeen|세븐틴|stray ?kids|스트레이 ?키즈|ateez|에이티즈|le ?sserafim|르세라핌|\bive\b|아이브|\bitzy\b|있지|\bexo\b|엑소|\biu\b|아이유|jungkook|정국|jimin|지민|jennie|제니|jisoo|지수|ros[eé]\b|로제|\blisa\b|리사|wonyoung|장원영|karina|카리나|\bsan\b.*ateez|g-?idle|여자아이들|\bnct\b|txt\b|enhypen|엔하이픈|boynextdoor|riize|라이즈|babymonster|베이비몬스터', re.I)
def is_idol(e, name=''):
    """아이돌 편: 파일 이름 kp- 또는 제목·채널·주제·원본 설명에 아이돌·K팝·그룹·멤버 이름(12/10 검토: 이름 앞머리만 보면 kp- 아닌 아이돌 편이 빠짐)."""
    if name.startswith('kp'): return True
    blob = ' '.join(json.dumps((e or {}).get(k), ensure_ascii=False) for k in ('title', 'channel_name', 'channel', 'topic', 'plan_id', 'plan_memo', 'source_meta', 'sources'))
    return bool(IDOL.search(blob))


def rank_people_fail(e, name=''):
    """사람(아이돌) 순위 편(kp-, Idol Unscripted, 제목·채널에 아이돌·멤버)은 4개까지, 춤 순위는 한 순위 10초 이상."""
    if not is_rank(e): return None
    ranks = {s.get('rank') for s in segs_of(e) if s.get('rank') is not None}
    if is_idol(e, name) and len(ranks) > RANK_MAX_PEOPLE:
        return f'사람 순위 편인데 {len(ranks)}개 — {RANK_MAX_PEOPLE}개 이하로 줄이고 한 순위를 길게(사용자 12/10 "top5 말고 top3·top4, 하나하나 길게")'
    if is_dance(e, name):
        tot = {}
        for s in segs_of(e):
            if s.get('rank') is not None and seg_len(s) is not None: tot[s['rank']] = tot.get(s['rank'], 0) + seg_len(s)
        short = {r: round(t, 1) for r, t in tot.items() if t < RANK_MIN_DANCE}
        if short: return f'춤 순위 화면 시간 {short}초 — 한 순위 {RANK_MIN_DANCE:g}초 이상, 춤 한 소절이 끝까지 보이게(사용자 12/10 "너무짧게끊겨서 춤 하나도안보여")'


# ---------- 12/11 장면 종류별 영상 높이 실패선(메인 결정) ----------
# 근거: 사용자 12/10 51·52 "양옆을 길게하더라도 춤추는건보여야지"(춤은 몸 전체 = 넓게 → 낮아짐),
#       사용자 12/11 iu20 "갑갑해보이는데"·12/09 24 "영상이 반밖에안보이노"(영상이 좁은 띠면 안 됨),
#       SKILL.md 영상 크기 표(실패 40%, 목표 60%). 16:9 원본 기준 폭 0.7 = 45%, 폭 0.5 = 63%.
# 춤 장면(몸 전체가 움직임)은 선명한 영상 45% 이상, 말·반응 장면은 60% 이상. 편 JSON 구간에 "scene": "dance"를 적은 것만 춤 장면이다(안 적으면 말 장면 60%).
SCENE_MIN = {'dance': .45, 'talk': .60}


def seg_kind(s):
    return 'dance' if str((s or {}).get('scene') or '').lower() == 'dance' else 'talk'


def longest_run(mask, gap):
    r = np.where(mask)[0]
    if not len(r): return 0
    best, s = 0, r[0]
    for p, q in zip(r, r[1:]):
        if q - p > gap: best = max(best, p - s + 1); s = q
    return max(best, r[-1] - s + 1)


def scene_line_fail(rows):
    """rows: [(구간 번호, 'dance'|'talk', 선명한 영상 높이 비율, 시작초, 끝초)]. 실패선 아래 구간을 모아 실패 문구."""
    bad = [(i, k, h, a, b) for i, k, h, a, b in rows if h < SCENE_MIN[k] - .005]
    if not bad: return None
    part = ', '.join(f'{i}번 {a:.1f}~{b:.1f}초 {"춤" if k == "dance" else "말"} {h:.0%}' for i, k, h, a, b in bad[:5])
    return (f'영상 높이가 장면 실패선 아래인 구간 {len(bad)}개({part}) — 춤 장면 {SCENE_MIN["dance"]:.0%}·말 장면 {SCENE_MIN["talk"]:.0%} 이상'
            f'(사용자 12/10 "춤추는건보여야지", 12/11 "갑갑해보이는데", SKILL 영상 크기 표). 춤 구간은 "scene": "dance"와 wide 0.6~0.7, 말 구간은 사람 쪽 폭 0.5 안팎')


def scene_heights(v, e):
    """구간마다 영상 칸 높이(화면 비율). make_short.py가 cues.json seg_rects에 남긴, 렌더가 실제로 놓은 칸 [y, 높이]를 쓴다.
    프레임으로 재 봤더니 영상 밖 자막·제목 글자가 선명한 줄로, 흰 벽·검은 정장이 흐린 줄로 잡혀 구간별 값이 틀렸다(puppy 21%, undercover 폭 0.6이 70%).
    편 전체 선명한 영상 칸은 gate.picture_fail이 프레임으로 따로 잰다. seg_rects가 없는 렌더러 편은 None."""
    c = cues_for(v); S = segs_of(e)
    if not c or not S or not c.get('seg_rects') or c.get('cuts') is None: return None
    b = [0.0] + [float(x) for x in c['cuts']] + [float(c.get('total') or dur(v))]
    R_ = c['seg_rects']
    if len(R_) != len(S) or len(b) - 1 != len(S): return None
    return [(i, seg_kind(s), R_[i][1] / H, b[i], b[i + 1]) for i, s in enumerate(S)
            if not any(s.get(x) for x in ('card', 'img', 'still', 'flash', 'freeze'))]


def scene_height_fail(v, e, name=''):
    """순위 편·아이돌·춤 편(예전 RANK_VIDEO_MIN 70%와 people_cut이 걸리던 편)에 장면 종류별 실패선을 건다. 전체 40% 하한은 gate.picture_fail이 그대로 본다."""
    if not (is_rank(e) or is_idol(e, name) or is_dance(e, name)): return None
    rows = scene_heights(v, e)
    if rows is None:   # 구간 경계를 모르는 렌더러 편: 편 전체 영상 칸으로, 전부 춤 구간이면 춤 선, 아니면 말 선
        y0, y1 = video_rect(v)
        if y1 - y0 < 40: return None
        k = 'dance' if segs_of(e) and all(seg_kind(s) == 'dance' for s in segs_of(e)) else 'talk'
        rows = [(0, k, (y1 - y0) / H, 0.0, dur(v))]
    return scene_line_fail(rows)


# ---------- 12/11 people_cut은 주인공만 ----------
# 왜: 무리 춤·거리 공연 장면은 구경꾼·촬영하는 사람이 화면 양끝에 늘 걸린다. 폭을 아무리 넓혀도(원본 가장자리) 그들은 잘려 있다.
# 사용자 지적(12/10 51·52 "춤추는건보여야지")은 춤추는 사람이 잘린 것이다. 그래서 주인공만 본다.
# 주인공 판정: (1) 키가 가장 큰 사람의 60% 이상인 사람 중 화면 가운데에 가장 가까운 사람 — 편집이 cx를 사람 쪽으로 맞추므로(people_frame) 주인공이 가운데에 온다.
#              (2) 그 사람과 같은 줄에 선 사람(키 ±15%, 발끝 높이 차가 칸 높이 8% 안) — 같이 추는 무리 댄서는 같은 거리·같은 바닥선에 선다. 뒤 구경꾼은 작고 발끝이 높다.
def protagonists(bx, vw=W, vh=H, group=True):
    """group=False(말·반응 장면): 말하는 사람 한 명만 주인공. 토크쇼·메이크업 의자 옆에 앉은 사람은 같은 줄에 있어도 구경꾼이다(undercover 메이크업·puppy 패널 6/6이 옆사람 때문에 잘림으로 잡힘)."""
    bx = [list(map(float, b)) for b in bx]
    if not bx: return []
    hmax = max(b[3] - b[1] for b in bx)
    big = [b for b in bx if b[3] - b[1] >= .6 * hmax]
    m = min(big, key=lambda b: abs((b[0] + b[2]) / 2 - vw / 2))
    hm = m[3] - m[1]
    if not group: return [m]
    return [b for b in bx if b is m or (abs((b[3] - b[1]) - hm) <= .15 * hm and abs(b[3] - m[3]) <= .08 * vh)]


def protag_cut(bx, vw=W, vh=H, edge=6, group=True, src_edge=(False, False)):
    # 양끝에 다 닿은 사람은 클로즈업(한 사람이 칸을 꽉 채움)이다. 잘린 게 아니라 크게 잡은 것(12/11 "갑갑해보이는데" — 크게 보여 달라는 쪽). 한쪽 끝에만 닿아야 잘린 사람이다.
    #  폭 90% 넘게 차는 사람도 클로즈업이다(undercover 18.6초 [50,1079]·8.0초 [0,1070] — 얼굴·상반신이 칸을 거의 채운 인터뷰, 몸이 밖으로 나간 게 아님).
    # src_edge=(왼, 오른): 그 구간 화면 끝이 원본 화면 끝과 같으면(cx 0·1, wide 1) 그쪽에 닿은 사람은 원본 카메라가 자른 것이다.
    #  편 전체 view 1.0 면제(people_cut_fail 첫 줄 "원본 가장자리에 선 사람은 더 넓힐 수 없다")와 같은 근거를 구간·가장자리마다 적용(12/11 2x-dance 41.1초·62.8초: cx 0 구간 왼쪽 끝 댄서).
    def cut(b):
        l, r = b[0] <= edge, b[2] >= vw - edge
        return l != r and (b[2] - b[0]) < .9 * vw and ((l and not src_edge[0]) or (r and not src_edge[1]))
    return any(cut(b) for b in protagonists(bx, vw, vh, group))


def src_edges(seg):
    """구간 화면의 왼쪽·오른쪽 끝이 원본 화면 끝과 같은지. make_short.py fit_vf: box로 먼저 자르고(x0..x1), wide<1이면 crop x=(원본폭-보이는폭)*cx."""
    bx = seg.get('box') or [0, 0, 1, 1]
    wd = num(seg.get('wide')) or 1.0
    cx = num(seg.get('cx')) if seg.get('cx') is not None else .5
    full = wd >= 1.0
    return (bx[0] <= 0 and (full or cx <= 0), bx[2] >= 1 and (full or cx >= 1))


EDGE = 6
def people_cut_fail(v, e, name=''):
    """24·40·51·52 춤 편: 세로로 꽉 채우려고 양옆을 잘라 춤추는 사람이 화면 밖으로 잘림("춤추는게 안보이면어떡해 양옆을 길게하더라도 춤추는건보여야지", "춤이 안보이잖아").
    영상 칸 안에서 사람(YOLO)을 찾고, 큰 사람 상자가 영상 칸 왼쪽·오른쪽 끝에 닿은 장면이 25% 넘으면 실패. 고치는 법: 편 JSON "view": 1.0(원본 폭 그대로, 위아래 흐림 채움)."""
    if not (is_dance(e, name) or is_idol(e, name)): return None   # 52 bts-games(제목에 dance 없음)도 "춤이 안보이잖아" — 아이돌 편은 전부 몸 동작이 핵심
    if num(e.get('view')) >= 1.0 or (segs_of(e) and all(num(s.get('wide')) >= 1.0 for s in segs_of(e))): return None   # 원본 폭 그대로 보여 준 편: 원본 가장자리에 선 사람은 더 넓힐 수 없다
    # 12/11 iu20(가족 상봉 대화, 춤 없음): 16:9 원본을 view 1.0으로 두면 영상이 화면 32%라 picture_fail(흐림 채움 제외)에 막힌다.
    # 얼굴 가까이 잡은 대화 편은 사람 쪽 폭만 보여 주는 게 사용자 지시("갑갑해보이는데", 원본 크게). 춤 편은 면제 불가, 사유에 사용자 원문 날짜 필수.
    sk = str(e.get('people_cut_skip') or '')
    if sk and not is_dance(e, name) and re.search(r'\d{1,2}/\d{1,2}', sk) and len(sk) >= 20: return None
    import people_frame as pf
    from PIL import Image
    y0, y1 = video_rect(v)
    if y1 - y0 < 100: return None
    d0 = dur(v); n = 16; cut = seen = 0
    c = cues_for(v) or {}; S = segs_of(e); RT = c.get('seg_rects')
    bd = [0.0] + [float(x) for x in (c.get('cuts') or [])] + [d0]

    def at(t):   # 그 초의 구간: 영상 칸(seg_rects), 춤 장면인지, 화면 끝이 원본 끝인지. 구간 정보가 없으면 편 전체 칸·춤
        if RT and S and len(RT) == len(S) == len(bd) - 1:
            k = max(0, min(len(S) - 1, sum(1 for x in bd[1:-1] if t >= x)))
            return (RT[k][0], RT[k][0] + RT[k][1]), seg_kind(S[k]) == 'dance', src_edges(S[k])
        return (y0, y1), True, (False, False)
    with tempfile.TemporaryDirectory() as d:
        fr = grab(v, [d0 * (i + .5) / n for i in range(n)], d)
        m = pf.model()
        for t, f in fr:
            (a0, a1), grp, se = at(t)
            im = Image.open(f).convert('RGB').crop((0, a0, W, a1))
            r = m(im, verbose=False, classes=[0], conf=.4)[0]
            bx = [b for b in r.boxes.xyxy.tolist() if (b[3] - b[1]) > .12 * (a1 - a0)]   # 무리 춤은 한 사람이 칸의 15~25%(2x-dance 실측)
            if not bx: continue
            seen += 1
            if protag_cut(bx, W, a1 - a0, EDGE, grp, se): cut += 1   # 12/11 구경꾼 말고 주인공(가운데 큰 사람과 같은 줄 댄서)만
    if seen >= 4 and cut / seen > .25: return f'주인공(춤추는 사람)이 화면 양옆에서 잘린 장면 {cut}/{seen} — 양옆을 자르지 말고 원본 폭 그대로(편 JSON "view": 1.0, 위아래는 흐림 채움)(사용자 12/10 "양옆을 길게하더라도 춤추는건보여야지")'


# 12/10 검토: 경계 없는 sora·pika가 Pikachu·Sora Aoi를, \bai\b가 주소 /ai/를 잡았다 → 낱말 경계 + 생성기 문맥, 주소·크레딧 칸은 뺀다
AI_WORD = re.compile(r'\bai[- ]?(generated|made|video|art|animation|created)\b|\bmade (with|by) ai\b|\b#?ai\b(?![-_./])|\baigc\b|ai영상|ai로 만든|ai 생성|\b(openai )?sora( ?2| ai|\b(?= video))|\bveo ?\d\b|\bkling( ?ai|\b)|\brunway ?(ml|gen-?\d)\b|\bhailuo\b|\bmidjourney\b|\bpika ?(labs|art|ai|\d(\.\d)?)\b|可灵|即梦|海螺|AI生成|AI動画', re.I)
URL_RE = re.compile(r'https?://\S+|www\.\S+|\b[\w-]+\.(com|net|org|io|tv)(/\S*)?', re.I)
UGC = re.compile(r'tiktok\.com|douyin\.com|instagram\.com|xiaohongshu|bilibili', re.I)
def ai_source_fail(e):
    """48 janmang "2등짜리 퍼그 저거 말고 교체해 저거 개 ai영상이잖아". 원본 정보에 AI 표시가 있으면 실패.
    틱톡·더우인·인스타 같은 개인 영상을 쓰면 편 JSON "ai_check"에 무엇을 보고 실제 영상이라고 판단했는지(올린 사람의 다른 영상·AI 라벨·움직임 이상) 적는다."""
    blob = json.dumps({k: e.get(k) for k in ('source_urls', 'sources', 'source', 'credit', 'credits', 'source_meta')}, ensure_ascii=False)
    for s in segs_of(e): blob += ' ' + json.dumps({k: s.get(k) for k in ('source', 'url', 'credit', 'source_meta')}, ensure_ascii=False)
    # AI 표시는 설명 글에서만 찾는다: 주소·크레딧(채널 이름) 칸은 빼고, 남은 글에서도 주소 모양은 지운다
    def text_only(x, key=''):
        if isinstance(x, dict): return ' '.join(text_only(v, k) for k, v in x.items() if not re.search(r'url|link|video|src|dl|extra$|reference|credit|who|handle|channel', str(k), re.I))
        if isinstance(x, list): return ' '.join(text_only(v, key) for v in x)
        return URL_RE.sub(' ', str(x)) if x is not None else ''
    desc = text_only({k: e.get(k) for k in ('sources', 'source', 'source_meta')}) + ' ' + ' '.join(text_only({k: s.get(k) for k in ('source', 'source_meta')}) for s in segs_of(e))
    m = AI_WORD.search(desc)
    if m: return f'원본 정보에 AI 표시 "{m.group(0)}" — AI로 만든 영상은 쓰지 않는다(사용자 12/10 "저거 개 ai영상이잖아")'
    if UGC.search(blob) and not str(e.get('ai_check') or '').strip():
        return '개인 영상(틱톡·더우인·인스타) 원본인데 ai_check 없음 — 클립마다 AI 영상이 아닌지 보고 근거를 적는다(사용자 12/10 "개 ai영상이잖아")'


# 12/10 검토: '형'이 형태·형사를, 언니·누나·오빠가 낱말 속·받아쓴 대사를 잡았다 → 한국어는 앞뒤가 낱말 경계(또는 조사)일 때만,
# 따옴표로 시작하는 받아쓴 대사 안의 호칭은 원본이 한 말이라 뺀다. 우리가 붙인 화자 이름표("Mom: …")·설명 자막·내레이션만 본다.
KO_PARTICLE = r'(?=$|[^가-힣]|(?:이|가|은|는|을|를|도|만|한테|에게|께|랑|이랑|하고|와|과|의|야|아|님|들)(?:$|[^가-힣]))'
WHO_WORD = re.compile(r'\b(mom|mommy|mum|dad|daddy|grandma|grandpa|wife|husband|sister|brother)\b|(?<![가-힣])(엄마|아빠|할머니|할아버지|언니|누나|오빠|형)' + KO_PARTICLE + r'|ママ|パパ|おばあ|おじい', re.I)
QUOTED = re.compile(r'^\s*["“”\'‘「『]')
def who_word_fail(e):
    """43 husky "Mom 맞아 ..? 남자목소린데 ? 그냥 주인, 사람 뭐 이런걸로 하던가". 관계·성별 단어를 자막에 쓰면 근거(원본 설명·자막·화면)를 who_check에 적는다. 없으면 Owner·사람."""
    T = all_sub_texts(e) + [str(s.get('narr') or '') for s in segs_of(e)]
    txt = ' \n '.join(t for t in T if not QUOTED.match(t))
    m = WHO_WORD.search(txt)
    if m and not str(e.get('who_check') or '').strip():
        return f'자막에 "{m.group(0)}" — 원본에서 확인한 근거를 who_check에 적거나 Owner·주인·사람으로 바꾼다(사용자 12/10 "Mom 맞아? 남자목소린데")'


def rank_groups(e):
    g = {}
    for s in segs_of(e):
        if s.get('rank') is not None: g.setdefault(s['rank'], []).append(s)
    return g


TALK_STYLES = ('line', 'say', 'quote', 'dialog', 'who', 'redbox')   # make_short STYLE 대사 박스


def talk_ep(e):
    """대사로 웃기는 편: 자막 중 따옴표 대사이거나 대사 스타일(line 등)인 줄이 TALK_SHARE 이상."""
    subs = [(t, st) for s in segs_of(e) for _, t, st in sub_items(s)]
    return len(subs) >= 4 and sum(x.strip()[:1] in '"“\'「『' or st in TALK_STYLES for x, st in subs) / len(subs) >= TALK_SHARE


CTX_STYLES = ('situ', 'narr', 'ctx')
def context_fail(e, name=''):
    """53 bp-roast "이게 대체 뭘 말하는 영상인지 모르겠어 쟤네들끼리 무슨 이야기하는지도 모르겠다고", 38 quiet-cats "말할거면 끝까지".
    대사로 웃기는 편은 순위(없으면 편)마다 첫 2초 안에 상황 한 줄(자막 style situ·narr·ctx 또는 구간 narr)이 있어야 한다. 대사 번역만 이어 붙이면 보는 사람이 무슨 얘기인지 모른다."""
    if not talk_ep(e): return None
    groups = rank_groups(e) or {'편': segs_of(e)}
    miss = []
    for r, ss in groups.items():
        t0 = None; ok = False; off = 0.0
        for s in ss:
            if s.get('narr'): ok = True; break
            a = float((s.get('src') or [0])[0])
            for t, _, st in sub_items(s):
                at = max(t - a, 0) + off   # 사전형도 시각을 읽는다(전에는 0으로 봐 늦게 나온 상황 줄도 통과)
                if st in CTX_STYLES and at <= 2.0: ok = True; break
            if ok: break
            off += seg_len(s) or 0
            if off > 2.0: break
        if not ok: miss.append(r)
    if miss: return f'대사 편인데 상황 한 줄 없는 순위 {miss} — 순위 첫 2초에 "누가 무슨 상황에서 무슨 얘기를 하는지" 한 줄(style situ)(사용자 12/10 "뭘말하는영상인지 모르겠어")'


# 12/10 검토: 'eat'·'먹'이 great·seat·"Dogs that eat everything"을 잡았다 → 음식 주제 낱말만
FOOD = re.compile(r'\bfoods?\b|\bsnacks?\b|\bmeals?\b|\bdishes\b|taste test|\bmukbang\b|먹방|음식|맛집|간식|요리|食べ物|料理|グルメ|美食', re.I)
def food_photo_fail(e, name=''):
    """42 us-food "순위 영상 시작때마다 뭘먹는지는 알려줘야지; 나레이션말고 사진으로 보여줘". 음식 순위 편은 순위마다 음식 사진(구간 still 또는 food_photo)이 있어야 한다."""
    if not is_rank(e) or not FOOD.search(name + ' ' + json.dumps(e.get('title'), ensure_ascii=False)): return None
    miss = [r for r, ss in rank_groups(e).items() if not any(s.get('still') or s.get('food_photo') for s in ss)]
    if miss: return f'음식 순위인데 음식 사진 없는 순위 {miss} — 순위 시작마다 무엇을 먹는지 사진(still·food_photo)으로(사용자 12/10 "나레이션말고 사진으로 보여줘 뭘먹는지")'


# ---------- 35 끝 말 잘림·41 원본 뒤 이야기 ----------
END_VOICE_DB = -35.0   # 목소리 칸(demucs vocals) RMS가 이보다 크면 말하는 중(ffmpeg silencedetect 관례 -30~-40dB)
END_WIN = 0.15         # 끊는 점 앞뒤 이만큼씩 재서 둘 다 말소리면 말 한가운데
def vocal_rms(wav, a, b):
    r = run('ffmpeg', '-v', 'info', '-hide_banner', '-ss', f'{max(a, 0):.3f}', '-to', f'{b:.3f}', '-i', wav, '-af', 'astats=measure_overall=RMS_level:measure_perchannel=none', '-f', 'null', '-')
    m = re.findall(r'RMS level dB: (-?[\d.]+|-inf)', r.stderr)
    return float(m[-1]) if m and m[-1] != '-inf' else -120.0


def vocals_near(src, t, pad=8.0):
    """원본 t초 둘레 목소리만(demucs htdemucs two-stems). 편 원본 분리본이 있으면 그것, 없으면 둘레 12초만 분리해 캐시."""
    for p in (src + '.sep/htdemucs/src/vocals.wav', src + '.sep/htdemucs/vocals.wav'):
        if os.path.exists(p): return p, 0.0
    a = max(0.0, t - pad); cache = f'{src}.endvoc.{a:.1f}.wav'
    if not os.path.exists(cache):
        with tempfile.TemporaryDirectory() as d:
            w = os.path.join(d, 'cut.wav')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.3f}', '-t', '12', '-i', src, '-ac', '2', '-ar', '44100', w], check=True)
            subprocess.run(['demucs', '--two-stems=vocals', '-n', 'htdemucs', '-o', d, w], check=True, capture_output=True)
            os.replace(os.path.join(d, 'htdemucs', 'cut', 'vocals.wav'), cache)
    return cache, a


def end_cut_fail(e, name=''):
    """35 nm22 "맨끝에 말이 좀 짤린다". 편 마지막 컷이 문장 끝(목소리 쉼)에서 끝나야 한다.
    받아쓰기(whisper) 말 끝은 실제보다 0.5~1.5초 일찍 찍혀(nm22 받아쓰기 650.86초, 목소리는 652.1초까지) speech_snap이 통과시켰다 →
    demucs로 뽑은 목소리 크기를 끊는 점 앞뒤 0.15초에서 재서 둘 다 -35dB 넘으면 말 한가운데로 본다. 원본 소리를 끈 편·끝 컷 소리를 끈 편은 뺀다."""
    import speech_snap as sp
    if e.get('renderer') == 'copy_chiangmai.py' and not e.get('keep_src_audio'): return None
    if e.get('renderer') == 'scripts/build_newsmotion.py': return None   # 12/11 포맷 Q: 스톡 영상 소리는 전부 끄고 우리 내레이션만(speech_snap과 같은 이유)
    src, C = sp.cuts(json.loads(json.dumps(e)))
    if not src or not C: return None
    if not os.path.isabs(src): src = os.path.join(REPO, src)
    if not os.path.exists(src): return None
    last = max(C, key=lambda c: c.b) if 'segs' in e else C[-1]
    seg = getattr(last, 'seg', None) or {}
    if num(seg.get('orig_vol', 1), 1) <= 0: return None
    wav, off = vocals_near(src, last.b)
    t = last.b - off
    pre, post = vocal_rms(wav, t - END_WIN, t), vocal_rms(wav, t, t + END_WIN)
    if pre > END_VOICE_DB and post > END_VOICE_DB:
        return f'마지막 컷 {last.b:.2f}초가 말 한가운데(목소리 앞 {pre:.0f}dB·뒤 {post:.0f}dB) — 문장이 끝나 목소리가 멎는 곳까지 늘린다(사용자 12/10 "맨끝에 말이 좀 짤린다")'


SINGLE_SRC_FORMATS = re.compile(r'copy_chiangmai|copy_gukppong|그림해설|치앙마이|국뽕|nm\d|cm\d', re.I)
def src_end_fail(e, name=''):
    """41 husky "좀 더 길게해 원본 뒤에 더있을거같은데". 원본 한 개를 따라가는 편(그림해설·국뽕 한 컷)은 원본을 끝까지 훑었다는 기록이 있어야 한다:
    편 JSON "src_end_check": {"src_dur": 원본 초, "used_to": 쓴 마지막 초, "after": "그 뒤에 무엇이 나오는지·왜 안 썼는지"}."""
    tag = ' '.join(str(e.get(k) or '') for k in ('renderer', 'format')) + ' ' + name
    if not SINGLE_SRC_FORMATS.search(tag): return None
    c = e.get('src_end_check')
    if not isinstance(c, dict) or not c.get('src_dur') or not str(c.get('after') or '').strip():
        return '원본 뒤 이야기 확인 기록(src_end_check: src_dur·used_to·after) 없음 — 원본을 끝까지 훑고 뒤에 더 웃긴 장면·결말이 있는지 적는다(사용자 12/10 "원본 뒤에 더있을거같은데")'
    if num(c.get('src_dur')) - num(c.get('used_to')) > 3 and len(str(c.get('after')).strip()) < 8:
        return f'원본이 {num(c.get("src_dur")) - num(c.get("used_to")):.0f}초 더 있는데 뒤 내용 설명이 없음 — after에 뒤 장면과 안 쓴 이유를 적는다'



# ---------- 50 undercover "산이가 나오는장면이빠진거같은데" / 47 iu20 "누구야 누구야 장면" ----------
KEY_KINDS = ('설정', '반전')


def key_moment_fail(e, name=''):
    """원본 하나로 만드는 편은 clips/moments.csv에 적은 그 원본의 설정·반전 순간을 다 쓰거나, 안 쓴 이유를 moment_skip에 적는다.
    12/10 50 undercover: 순간 기록엔 '11~27초 산이 82세 할아버지로 변장'(설정)이 있었는데 편은 176.8초 춤판부터 시작해 할아버지가 산이라는 걸 안 보여 줌.
    moment_skip = {"11-27": "안 쓴 이유 8자 이상"}."""
    import moments
    urls = json.dumps(e.get('source_urls') or {}, ensure_ascii=False) + ' ' + str(e.get('source') or '')
    vids = {moments.vid(u) for u in re.findall(r'https?://[^\s"\']+', urls)} - {None, ''}
    if len(vids) != 1: return None
    v = vids.pop()
    rows = [r for r in moments.load(moments.MOM, moments.MC) if r.get('vid') == v and r.get('kind') in KEY_KINDS]
    if not rows: return None
    used = [tuple(map(float, s['src'][:2])) if isinstance(s.get('src'), list) else (float(s.get('a', 0)), float(s.get('b', 0)))
            for s in segs_of(e) if isinstance(s.get('src'), list) or s.get('b') is not None]
    for s in e.get('must_show') or []:
        try: used.append((float(s[0]), float(s[1])))
        except Exception: pass
    skip = {str(k): str(w) for k, w in (e.get('moment_skip') or {}).items()}
    miss = []
    for r in rows:
        a, b = float(r['a']), float(r['b'])
        hit = sum(max(0.0, min(b, y) - max(a, x)) for x, y in used)
        key = f"{r['a'].rstrip('0').rstrip('.')}-{r['b'].rstrip('0').rstrip('.')}"
        if hit >= min(1.5, (b - a) * .3) or any(k.replace(' ', '') in (key, f"{int(a)}-{int(b)}") and len(w) >= 8 for k, w in skip.items()): continue
        miss.append((f"{int(a)}-{int(b)}", f"{int(a)}~{int(b)}초 {r['kind']} '{r['what'][:30]}'"))
    if miss: return f'원본의 설정·반전 순간을 안 씀: {"; ".join(m for _, m in miss[:3])} — 넣거나 moment_skip에 "{miss[0][0]}": "안 쓴 이유"(사용자 12/10 "산이가 나오는장면이빠진거같은데 … 길어져도되니까")'


SCREEN_KEYS = ('video_h', 'video_y', 'video_w', 'video_x', 'view', 'fit')   # 화면 위 영상 칸 크기·위치를 정하는 키(구간마다 바꾸면 컷마다 칸이 커졌다 작아짐)


def frame_size_fail(e):
    """12/10 사용자 규칙 "편 안에서 영상 크기·위치를 바꾸지 않는다": 구간마다 영상 칸 크기·위치 키를 다르게 주면 실패.
    그림·카드·사진(type draw/card/photo, card·flash·freeze) 구간은 원본 영상 칸이 아니라 뺀다. 원본 안에서 자르는 자리(cx·crop x)는 칸이 그대로라 본다지 않는다."""
    if not isinstance(e, dict): return None
    S = e.get('segments') if isinstance(e.get('segments'), list) else e.get('segs') if isinstance(e.get('segs'), list) else []
    seen = {}
    for i, s in enumerate(S):
        if not isinstance(s, dict) or s.get('type') in ('draw', 'card', 'photo', 'image', 'still') or any(s.get(k) for k in ('card', 'flash', 'freeze', 'photo', 'image', 'still')): continue
        crop = s.get('crop') if isinstance(s.get('crop'), dict) else {}
        key = tuple(json.dumps(s.get(k, e.get(k))) for k in SCREEN_KEYS) + (json.dumps(crop.get('h', (e.get('crop') or {}).get('h') if isinstance(e.get('crop'), dict) else None)),)
        seen.setdefault(key, []).append(i)
    if len(seen) <= 1: return None
    parts = [f"{','.join(map(str, v[:4]))}번 " + ' '.join(f'{k}={x}' for k, x in zip(SCREEN_KEYS + ('crop.h',), key) if x != 'null') for key, v in list(seen.items())[:3]]
    return f'편 안에서 영상 칸 크기·위치가 {len(seen)}가지: ' + ' / '.join(parts) + ' — 한 편은 한 칸으로(구간별 video_h·video_y·crop.h·view 지우기)'


def stair_fail(e):
    """12/11 포맷 계단 자막+밈 컷(참고 sRIdViB-W4o 알러지원숭이, docs/ref-allergy/분석.md 5번)을 make_short "stairs"·"inserts"로 쓸 때 참고와 어긋나면 실패.
    - 문장 묶음은 2줄 이상, 줄 시각은 차례대로, 묶음 끝은 마지막 줄 뒤(참고 12묶음 모두 2~3줄이 아래로 쌓인 뒤 한꺼번에 사라짐)
    - 이어지는 두 묶음의 강조색이 같으면 실패(참고는 문장마다 하늘·노랑·초록·분홍·보라로 바뀜)
    - 묶음끼리 시간이 겹치면 실패(참고는 앞 묶음이 사라진 뒤 다음 묶음)
    - 밈 컷은 0.9~4.1초(참고 부엉이 3.2·고릴라 4.0·용암 1.0초), 그 순간 말(word)과 이유(why)를 적고, word가 앞뒤 1.5초 안 계단 자막에 있어야 한다
    - 계단 자막·밈 컷을 쓰면 window(둥근 칸, radius > 0)도 있어야 한다(참고는 폭 78% 둥근 칸 위에 자막을 쌓음)"""
    if not isinstance(e, dict): return None
    if e.get('layout') == 'dubclip': return None   # 12/11 포맷 S inserts는 {at, end, kind} 꼴(진짜 동물 사진 끼우기) — gate.dubclip_fail이 따로 잰다
    G, I = e.get('stairs') or [], e.get('inserts') or []
    if not G and not I: return None
    bad = []
    win = e.get('window') if isinstance(e.get('window'), dict) else {}
    if not (win.get('radius') or 0) > 0: bad.append('window.radius 없음(둥근 칸 없이 계단 자막·밈 컷)')
    prev_c, prev_end = None, -1
    for i, g in enumerate(G):
        L = g.get('lines') or []
        if len(L) < 2: bad.append(f'{i}번 묶음 {len(L)}줄(2줄 이상)')
        ts = [l[0] for l in L]
        if ts != sorted(ts): bad.append(f'{i}번 묶음 줄 시각이 거꾸로')
        if L and not g.get('end', 0) > ts[-1] + 0.2: bad.append(f'{i}번 묶음 끝 {g.get("end")}가 마지막 줄 {ts[-1]} 뒤 0.2초 안')
        if L and ts[0] < prev_end - 0.05: bad.append(f'{i}번 묶음이 앞 묶음과 겹침({ts[0]} < {prev_end})')
        c = tuple(g.get('color') or ()) or None
        if c and c == prev_c: bad.append(f'{i}번 묶음 강조색이 앞 묶음과 같음 {list(c)}')
        prev_c, prev_end = c, g.get('end', 0)
    for k, s in enumerate(I):
        d = s.get('b', 0) - s.get('a', 0)
        if not 0.9 <= d <= 4.1: bad.append(f'밈 컷 {k}번 {d:.1f}초(0.9~4.1)')
        if not s.get('why') or not s.get('word'): bad.append(f'밈 컷 {k}번 word·why 없음')
        elif not any(s['word'] in tx and abs(t - s['a']) <= 1.5 for g in G for t, tx in (g.get('lines') or [])):
            bad.append(f'밈 컷 {k}번 "{s["word"]}"가 {s["a"]}초 앞뒤 1.5초 자막에 없음(말과 상관없는 끼워 넣기)')
    if bad: return '계단 자막·밈 컷이 참고(sRIdViB-W4o)와 어긋남: ' + ' / '.join(bad[:4])


def check(v, e, name):
    """gate.check()가 부른다. 실패 이유 목록."""
    c = cues_for(v)
    # abrupt_end_fail은 gate에 안 건다: 실제 지적 편 jp20(끝 0.3초 소리 1%)을 못 잡고 지적 없는 refmorgan·via21·nm23(96~108%)을 떨어뜨렸다(12/09 실측) → 판정 문항 title_match로 본다
    fns = [lambda: rank_len_fail(e), lambda: credit_switch_json_fail(e), lambda: sfx_fail(e, c), lambda: preview_any_fail(e, name), lambda: topic_fail(e, name),
           lambda: narr_intro_fail(e, name), lambda: copy_format_fail(e, name), lambda: rank_overlay_fail(v, e, name), lambda: scene_height_fail(v, e, name), lambda: credit_screen_fail(v, e, name),
           lambda: broken_audio_fail(v, e), lambda: music_overlap_fail(v, e), lambda: sub_visible_fail(v, e, name),
           lambda: seg_min_fail(e), lambda: rank_people_fail(e, name), lambda: people_cut_fail(v, e, name), lambda: ai_source_fail(e), lambda: who_word_fail(e),
           lambda: context_fail(e, name), lambda: food_photo_fail(e, name), lambda: end_cut_fail(e, name), lambda: src_end_fail(e, name), lambda: key_moment_fail(e, name), lambda: bgm_want_fail(e, name), lambda: frame_size_fail(e), lambda: stair_fail(e)]
    def one(f):
        try: return f()
        except Exception as x: return f'요청 검사 오류로 통과 못 함({type(x).__name__}: {str(x)[:80]})'   # 못 재면 실패(통과로 넘기지 않는다)
    import gate
    out = gate.pmap(one, fns, workers=len(fns))   # 12/10 서로 독립이라 동시에(순서는 그대로)
    return [x for x in out if x]


if __name__ == '__main__':
    a = sys.argv[1:]; v = a[0]
    name = os.path.basename(v).rsplit('.', 1)[0]
    ep = a[a.index('--ep') + 1] if '--ep' in a else f'{REPO}/episodes/{name}.json'
    e = json.load(open(ep)) if os.path.exists(ep) else {}
    only = a[a.index('--only') + 1].split(',') if '--only' in a else None
    fns = {'rank_len': lambda: rank_len_fail(e), 'credit_json': lambda: credit_switch_json_fail(e), 'sfx': lambda: sfx_fail(e, cues_for(v)),
           'preview': lambda: preview_any_fail(e, name), 'topic': lambda: topic_fail(e, name), 'narr_intro': lambda: narr_intro_fail(e, name),
           'copy_format': lambda: copy_format_fail(e, name), 'rank_overlay': lambda: rank_overlay_fail(v, e, name), 'scene_height': lambda: scene_height_fail(v, e, name), 'credit_screen': lambda: credit_screen_fail(v, e, name),
           'abrupt_end': lambda: abrupt_end_fail(v, e), 'broken_audio': lambda: broken_audio_fail(v, e), 'music_overlap': lambda: music_overlap_fail(v, e),
           'sub_visible': lambda: sub_visible_fail(v, e, name), 'seg_min': lambda: seg_min_fail(e), 'rank_people': lambda: rank_people_fail(e, name),
           'people_cut': lambda: people_cut_fail(v, e, name), 'ai_source': lambda: ai_source_fail(e), 'who_word': lambda: who_word_fail(e), 'context': lambda: context_fail(e, name), 'food_photo': lambda: food_photo_fail(e, name),
           'end_cut': lambda: end_cut_fail(e, name), 'src_end': lambda: src_end_fail(e, name), 'key_moment': lambda: key_moment_fail(e, name), 'bgm_want': lambda: bgm_want_fail(e, name), 'frame_size': lambda: frame_size_fail(e), 'stair': lambda: stair_fail(e)}
    bad = 0
    for k, f in fns.items():
        if only and k not in only: continue
        try: r = f()
        except Exception as x: r = f'(검사 오류 {type(x).__name__}: {x})'
        print(('FAIL ' if r else 'ok   ') + k + (': ' + r if r else '')); bad += bool(r)
    sys.exit(1 if bad else 0)
