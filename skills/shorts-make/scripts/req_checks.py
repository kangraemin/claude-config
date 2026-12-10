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
OCR_LANGS = {'ko': 'ko-KR,en-US', 'en': 'en-US', 'ja': 'ja-JP,en-US'}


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
RANK_VIDEO_MIN = .70     # 순위 편 영상 칸 높이 하한(화면 비율). rankfull 기본(제목 띠 400px 아래 꽉) = 79%. 2x-dance(top 760) = 60%로 "영상이 반밖에 안 보이노"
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
    순위 편: 영상 칸이 화면 70% 이상이고, 순위 목록(숫자·이름표)은 영상 칸 안 왼쪽 위에 얹는다(제목 띠·영상 밖·아래·오른쪽 금지)."""
    if not is_rank(e): return None
    y0, y1 = video_rect(v)
    if y1 - y0 < 40: return None
    if (y1 - y0) / H < RANK_VIDEO_MIN: return f'순위 편 영상 칸이 화면의 {(y1 - y0) / H:.0%}뿐({RANK_VIDEO_MIN:.0%} 미만) — 영상을 제목 띠 아래 끝까지 꽉 채우고 순위 목록은 그 위에 얹는다(사용자 12/09 "영상이 반밖에안보이노")'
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
    return [r for r in res if re.search(r'source\s*[:：]|원본[^:：]{0,6}[:：]|元動画|출처[^:：]{0,6}[:：]', r[0], re.I)]   # "원본 틱톡:moximoments"(cm6)도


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
        if txt and not re.search(r'[@\w]{3,}', re.sub(r'^\W*(元動画|原本|원본|Source)\W*', '', txt, flags=re.I)): txt = None   # 12/10 babyjp: OCR이 출처 줄을 '元動画：'와 계정 이름 두 조각으로 나눠 읽어 같은 출처가 '바뀐' 걸로 잡힘 → 라벨만 읽힌 장은 못 읽은 장으로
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
    subs = [str(x[2]) for s in S for x in (s.get('subs') or []) if isinstance(x, (list, tuple)) and len(x) > 2]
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
SFX_BANNED = {'scratch': '사용자 12/08 cm6 "지퍼지지직 소리 존나듣기싫음"', 'zip': '사용자 12/08 cm6 "지퍼지지직 소리 존나듣기싫음"'}
CARTOON = re.compile(r'pop|boing|whistle|bloop|bubble|chomp|crunch|slide|snicker|honk|squeak|cartoon|scratch|zip', re.I)
BGM_BANNED = {'qkthr': '사용자 12/09 cm6 "브금도 저거말고 jack stauer 그걸로넣어"', 'dreamer': '사용자 12/09 shelter "앞으로 저 배경음쓰지마 개노잼이니까"'}
TOUCHING = re.compile(r'감동|뭉클|눈물|재회|입양|보호소|구조|이별|comfort|reunion|rescue|shelter|泣|感動|再会')


def used_sfx(e, c):
    names = []
    for s in segs_of(e):
        for x in s.get('sfx') or []:
            names.append(str(x[0] if isinstance(x, (list, tuple)) else (x.get('name') or x.get('file')) if isinstance(x, dict) else x))
    tr = e.get('transition') or {}
    if isinstance(tr, dict) and tr.get('sfx'): names.append(str(tr['sfx']))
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


def music_overlap_fail(v, e):
    """사용자 12/09 13 tw20 "브금이랑 존나 겹치는 부분이있어". 구간 평균(50%)만 보던 자동 끄기가 구간 안 짧은 원본 노래를 놓쳤다.
    make_short 편: 구간마다 원본 0.5초 칸 음악 여부(source_music.music_mask)를 완성본 시각에 옮겨, 우리 배경음악이 켜진 채 원본 음악 칸이 1.5초 넘게 이어지면 실패."""
    if not e or not e.get('bgm') or e.get('renderer') or not e.get('segments'): return None
    c = cues_for(v)
    if not c or not c.get('has_bgm'): return None
    import source_music as sm
    off = [(float(a), float(b)) for a, b in c.get('bgm_off_spans') or []]
    starts = [0.0] + [float(x) for x in c.get('cuts') or []]
    run_t, worst, at = 0.0, 0.0, None
    for i, s in enumerate(segs_of(e)):
        if i >= len(starts) or not s.get('src') or s.get('card') or s.get('still'): continue
        if float(s.get('orig_vol', e.get('orig_vol', 1.0)) or 0) == 0: continue   # 12/10 원본 소리를 끈 구간은 원본 노래가 안 들려 겹칠 수 없다(via-china-street-test 오탐)
        src = s.get('source') or e.get('source')
        src = src if os.path.isabs(src) else os.path.join(REPO, 'episodes', src) if not os.path.exists(src) else src
        if not os.path.exists(src): continue
        try: mask = sm.music_mask(src)
        except Exception: continue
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
    if not name.startswith('nm'): return None
    S = segs_of(e)
    if not S: return None
    s0 = S[0]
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


def check(v, e, name):
    """gate.check()가 부른다. 실패 이유 목록."""
    c = cues_for(v)
    # abrupt_end_fail은 gate에 안 건다: 실제 지적 편 jp20(끝 0.3초 소리 1%)을 못 잡고 지적 없는 refmorgan·via21·nm23(96~108%)을 떨어뜨렸다(12/09 실측) → 판정 문항 title_match로 본다
    fns = [lambda: rank_len_fail(e), lambda: credit_switch_json_fail(e), lambda: sfx_fail(e, c), lambda: preview_any_fail(e, name), lambda: topic_fail(e, name),
           lambda: narr_intro_fail(e, name), lambda: copy_format_fail(e, name), lambda: rank_overlay_fail(v, e, name), lambda: credit_screen_fail(v, e, name),
           lambda: broken_audio_fail(v, e), lambda: music_overlap_fail(v, e), lambda: sub_visible_fail(v, e, name)]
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
           'copy_format': lambda: copy_format_fail(e, name), 'rank_overlay': lambda: rank_overlay_fail(v, e, name), 'credit_screen': lambda: credit_screen_fail(v, e, name),
           'abrupt_end': lambda: abrupt_end_fail(v, e), 'broken_audio': lambda: broken_audio_fail(v, e), 'music_overlap': lambda: music_overlap_fail(v, e),
           'sub_visible': lambda: sub_visible_fail(v, e, name)}
    bad = 0
    for k, f in fns.items():
        if only and k not in only: continue
        try: r = f()
        except Exception as x: r = f'(검사 오류 {type(x).__name__}: {x})'
        print(('FAIL ' if r else 'ok   ') + k + (': ' + r if r else '')); bad += bool(r)
    sys.exit(1 if bad else 0)
