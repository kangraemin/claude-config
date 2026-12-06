"""보내기 전 통합 검사. 렌더러와 상관없이 모든 편에 돈다. 하나라도 실패면 종료코드 1 → tg_send_video.sh가 안 보낸다.
쓰기: gate.py 영상 [--ep 에피소드.json] [--mix 기록]   /   gate.py --all 영상1 ... (다섯 채널이 다 있어야 통과)
      gate.py 영상 --sheet  → 눈으로 볼 장면판 <영상>.sheet.jpg (본 뒤 <영상>.review.json 작성)
검사마다 사용자 말을 옆에 적었다. 재미와 번역 자연스러움은 여기서 판정하지 못한다."""
import glob, hashlib, json, os, re, subprocess, sys, tempfile
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
REPO = '/Users/ram/programming/vibecoding/쇼츠'
# 채널 이름(파일 앞글자) → (채널, 보는 사람 언어)
CH = {'kp': ('연예인', 'en'), 'ce': ('연예인', 'en'), 'dr': ('연예인', 'en'), 'an': ('동물', 'en'), 'fr3': ('외국인3', 'en'),
      'vb': ('해외바이럴', 'ko'), 'gp': ('해외바이럴', 'ko'), 'nm': ('국뽕', 'ko'), 'via': ('Viral in Asia', 'en'),
      'jp': ('일본 채널', 'ja'),  # 12/05 "한국 영상을 일본에도 내는 채널"
      'cp': ('요즘것들', 'ko'),
      'cm': ('해외바이럴', 'ko')}  # 12/05 cp=쿠팡 파트너스 @yojeum-geotdeul, 12/06 cm=안녕! 치앙마이 포맷(실제↔선화, copy_chiangmai.py)


def channel(name):
    p = re.match(r'(fr3|[a-z]+)', name)
    return CH.get(p.group(1)) if p else None


def texts(e):
    """화면에 나오는 글만."""
    out = []
    def walk(x):
        if isinstance(x, str): out.append(x)
        elif isinstance(x, list): [walk(i) for i in x]
        elif isinstance(x, dict): [walk(x[k]) for k in ('text', 'label', 'line1', 'line2', 'labels') if k in x]
    for k in ('title', 'hook', 'header', 'subs', 'narration', 'narr', 'rank', 'comments'): walk(e.get(k))
    for s in e.get('segments', []):
        for k in ('subs', 'narr', 'stickers'): walk(s.get(k))
    return out


def lang_fail(e, lang):
    t = texts(e)
    if not t: return '화면 글을 하나도 못 찾음'
    bad = [x for x in t if re.search('[가-힣]', x)]
    if lang == 'en' and bad: return f'영어 채널인데 한글 {len(bad)}줄: {bad[0][:20]}'
    if lang == 'ko' and len(bad) < len(t) * .5: return '한국어 채널인데 한글이 절반도 안 됨'
    if lang == 'ja':
        if bad: return f'일본 채널인데 한글 {len(bad)}줄: {bad[0][:20]}'
        if sum(bool(re.search('[ぁ-んァ-ン]', x)) for x in t) < len(t) * .5: return '일본 채널인데 가나 글이 절반도 안 됨'


def bgm_fail(e, name):
    """12/05 "모든영상이 왜 bgm이 같냐": 곡은 episodes/assets/bgm.json 목록에서 분위기로 고르고, 같은 채널 최근 3편과 같으면 실패."""
    b = e.get('bgm')
    b = b.get('file') if isinstance(b, dict) else b
    if not b: return None
    pool = json.load(open(f'{REPO}/episodes/assets/bgm.json'))
    k = os.path.basename(b)
    if k not in pool: return f'배경음악 {k}가 bgm.json 목록에 없음(분위기·저작권 표기 없음)'
    if not e.get('bgm_why'): return '배경음악 고른 이유(bgm_why: 이 편 분위기 ↔ 곡 분위기) 없음'
    pre = re.match(r'(fr3|[a-z]+)', name).group(1)
    eps = [f for f in os.listdir(f'{REPO}/episodes') if f.endswith('.json') and re.match(r'(fr3|[a-z]+)', f).group(1) == pre and f[:-5] != name]
    eps = sorted(eps, key=lambda f: os.path.getmtime(f'{REPO}/episodes/{f}'))[-3:]
    for f in eps:
        o = json.load(open(f'{REPO}/episodes/{f}')).get('bgm')
        o = o.get('file') if isinstance(o, dict) else o
        if o and os.path.basename(o) == k: return f'배경음악 {k}가 같은 채널 최근 편 {f}와 같음'


def open_fail(e):
    """12/05 "나레이션으로 시작이 어울리는 영상이랑 아닌 것들이랑 구분해": 내레이션으로 시작하면 왜 필요한지(open_why) 적는다."""
    g = e.get('segments') or []
    if g and g[0].get('narr') and not e.get('open_why'):
        return '내레이션 시작 이유(open_why) 없음 — 맥락 없이는 못 알아듣는 영상만 내레이션으로 연다(references/variations.md 시작)'


JOB = re.compile(r'actress|actor|idol|singer|배우|아이돌|가수|女優|俳優|アイドル|歌手', re.I)
def identity_fail(e):
    """12/06 치어리더 하지원을 배우로 착각해 'Actress' 제목으로 보냄: 제목에 직업을 쓰면 원본 설명·태그로 확인한 근거(identity_note)를 적는다."""
    t = e.get('title') or (e.get('channel') or {}).get('title') or ''
    t = ' '.join(t) if isinstance(t, list) else str(t)
    if JOB.search(t) and not e.get('identity_note'):
        return f'제목에 직업({JOB.search(t).group(0)})을 썼는데 확인 근거(identity_note) 없음 — 원본 설명·태그로 누구인지 확인한다(동명이인)'


def must_show_fail(e):
    """12/05 "30초 부근에 정답안보여주고 넘어가지는거같은데 ?", "다른거짤린건없니": 원본의 정답·이름표·반전 화면을 컷에서 빼먹음.
    make_short 편은 원본에서 꼭 보여야 할 순간을 must_show [[원본 시작, 끝, "무엇"]]으로 적는다(색·장면 검출로 찾은 것 전부).
    각 순간이 구간 src에 80% 이상 들어가야 통과. 정말 없으면 "must_show": [] + must_show_why."""
    g = e.get('segments') or []
    if not g or not all(isinstance(s.get('src'), list) for s in g): return None
    if 'must_show' not in e: return '원본 정답·이름표·반전 순간 목록(must_show) 없음 — 원본에서 전부 찾아 적는다'
    if not e['must_show'] and not e.get('must_show_why'): return 'must_show가 비었는데 이유(must_show_why) 없음'
    for a, b, what in e['must_show']:
        got = sum(max(0, min(b, s['src'][1]) - max(a, s['src'][0])) for s in g)
        if got < (b - a) * .8: return f'원본 {a}~{b}초 "{what}"가 컷에서 빠짐({got:.1f}/{b - a:.1f}초만 들어감)'


REF_COVER, REF_TAIL, REF_WIN, REF_EXTRA = .85, 2, 1.0, 4.0
def ref_extra(hits, g, win=REF_WIN):
    """12/07 "저건 참고용이고 … 그 원본에서 더 많은 부분을 자르던가 다른 부분도 포함하던가": 우리 구간 중 참고가 안 쓴 원본 초."""
    used = sorted((st, st + win) for _, st, _ in hits)
    out = 0.0
    for a, b in g:
        cut = [(max(a, x), min(b, y)) for x, y in used if min(b, y) > max(a, x)]
        m, last = 0.0, a
        for x, y in cut:
            m += max(0, y - max(x, last)); last = max(last, y)
        out += (b - a) - m
    return out

def ref_cover(hits, g, drops=(), win=REF_WIN):
    """참고 창(믿을 만한 것)마다 원본 [t, t+win]이 우리 구간에 반 넘게 들어갔나. (덮은 비율, 빠진 참고 초, 끝 창 빠짐)"""
    hits = [h for h in hits if not any(x <= h[0] < y for x, y, *_ in drops)]
    if not hits: return 1.0, [], False
    cov = lambda st: sum(max(0, min(st + win, y) - max(st, x)) for x, y in g) >= win * .5
    miss = [t for t, st, _ in hits if not cov(st)]
    tail = [h for h in sorted(hits)[-REF_TAIL:] if not cov(h[1])]
    return 1 - len(miss) / len(hits), miss, bool(tail)


ARC = ('기', '승', '전', '결')
def arc_fail(e):
    """참고를 받아 만드는 편은 재미의 기승전결이 있어야 한다(12/07 사용자 "2,3 기반으로 완성된 (재미의 기승전결이 있는) 쇼츠 제작").
    arc = {"기": [완성본 초 a, b, "무엇을 깔아 두나"], "승": [...], "전": [... 뒤집힘·터짐], "결": [... 마무리·여운]}"""
    if not (isinstance(e.get('source_urls'), dict) and e['source_urls'].get('reference')): return None
    a = e.get('arc')
    if not isinstance(a, dict) or any(k not in a for k in ARC): return 'arc(재미의 기승전결: 기·승·전·결 완성본 초와 무엇) 없음 — 참고 분석과 원본 분석으로 짠다'
    try: t = [(float(a[k][0]), float(a[k][1]), str(a[k][2])) for k in ARC]
    except Exception: return 'arc 칸은 [시작 초, 끝 초, "무엇"] 꼴'
    if any(b <= x for x, b, _ in t) or any(t[i + 1][0] < t[i][0] for i in range(3)): return 'arc 기→승→전→결 순서·시각이 어긋남'
    if any(len(w) < 4 for _, _, w in t): return 'arc 칸마다 무엇이 일어나는지 적는다'


def moments_fail(e):
    """긴 유튜브 원본은 끝까지 훑어 구간별 재밌는 순간을 clips/moments.csv에 남겨야 보낸다(12/07 사용자 "원본볼때마다 구간별로 재밌는포인트 텍스트로저장해둔다며")."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import moments
    r = moments.check_fail(e)
    return f'재밌는 순간 기록: {r}' if r else None


def ref_cover_fail(e):
    """12/07 "잇지영상 전부다 짜르면 어떡해 ox다짤랐구만", "산이영상도 열차 뒷부분 왜짤라", "왜 이야기를 끝까지 안하고 끝냈는지".
    참고 쇼츠가 원본 세 곳(374·245·388초)을 이어 54초 이야기를 만들었는데, 우리는 2분 조각(243~363초)만 받아 가운데 대사 8조각 19초만 썼다.
    산이 두 편도 참고는 원본 66초·36초까지 가는데 우리는 42초·33초에서 끊었다(이야기 끝 빠짐).
    참고가 쓴 구간은 조회수로 검증된 이야기 한 편이다. 만든 쪽이 적은 목록을 믿지 않고, 이 검사가 직접 참고 소리를 원본 전체와 맞대서
    참고 창의 85% 이상과 마지막 두 창(결말)이 우리 구간에 들어갔는지 본다. 참고 창을 빼야 하면 ref_drop [[참고 a, b, "이유"]]."""
    u = e.get('source_urls') or {}
    if not (isinstance(u, dict) and u.get('reference')): return None
    rf, src = e.get('ref_file'), e.get('source')
    if not rf or not os.path.exists(rf): return '참고 쇼츠가 있는데 참고 영상 파일(ref_file) 없음 — 받아서 경로를 적는다'
    if not src or not os.path.exists(src): return f'원본 파일 없음({src}) — 원본 전체를 받는다(조각 금지)'
    g = spans(e)
    if not g: return None
    import ref_locate
    hits = ref_locate.trusted(ref_locate.locate(rf, src, REF_WIN), REF_WIN)
    if len(hits) < 3: return '참고 소리가 원본과 거의 안 맞음 — 원본이 조각이거나 다른 영상이다(원본 전체를 받는다)'
    r, miss, tail = ref_cover(hits, g, e.get('ref_drop') or [])
    if r < REF_COVER: return f'참고 이야기의 {r:.0%}만 씀({REF_COVER:.0%} 미만) — 빠진 참고 초: ' + ','.join(f'{t:.0f}' for t in miss)[:160]
    if tail: return '참고의 마지막 장면(이야기 결말)이 빠짐 — 끝까지 보여 준다'
    extra = ref_extra(hits, g)
    if extra < REF_EXTRA: return f'참고가 쓴 장면 밖 원본을 {extra:.1f}초만 씀({REF_EXTRA}초 미만) — 참고는 참고용이다. 원본에서 더 길게 자르거나 다른 장면을 더 넣는다'


def in_ref(e, a, b):
    """참고 쇼츠가 그대로 이어 쓴 구간은 이미 편집된 것이라 통째 검사에서 뺀다(ref_spans [[a, b, "장면"]])."""
    return any(x - .3 <= a and b <= y + .3 for x, y, *_ in (e.get('ref_spans') or []))


def spans(e):
    """설정 형식마다 원본 연속 구간 [(a,b)] 을 뽑는다."""
    out = []
    for s in e.get('segments') or []:
        if isinstance(s.get('src'), list): out.append(tuple(s['src'][:2]))
    for s in e.get('segs') or []:
        if isinstance(s, dict) and 'a' in s: out.append((s['a'], s['b']))
    for s in e.get('keep') or []: out.append(tuple(s[:2]))
    for s in e.get('clips') or []:
        if isinstance(s, dict) and 'src_in' in s: out.append((s['src_in'], s['src_out']))
    return [(a, b) for a, b in out if b > a]


SPAN_MAX, SPAN_AVG = 15, 10
def edit_fail(e):
    """12/06 "놀람민국 저건 그냥 냅다 통째로자르기만한건데", "진짜개노잼": 방송 50초를 구간 3개로 통째로 잘라 붙임(가장 긴 구간 32초).
    원본 한 구간을 15초 넘게 이어 쓰거나 평균 구간이 10초를 넘으면 편집 안 한 것으로 막는다."""
    g = [(a, b) for a, b in spans(e) if not in_ref(e, a, b)]   # 참고가 그대로 쓴 구간은 이미 편집된 것
    if not g: return None
    L = [b - a for a, b in g]
    if max(L) > SPAN_MAX: return f'원본을 {max(L):.0f}초 통째로 씀({SPAN_MAX}초 넘음) — 재밌는 순간만 남기고 잘라 낸다'
    if sum(L) / len(L) > SPAN_AVG: return f'구간 평균 {sum(L) / len(L):.0f}초({SPAN_AVG}초 넘음) — 통째 자르기'


def fun_fail(e):
    """12/06 via12 교장 셔플 댄스 "도대체 이건 왜올린거", 조회수만 보고 고름: 왜 재밌는지와 그 순간(완성본 초)을 적는다.
    fun = {"why": "이건 ~ 때문에 재밌다", "hook": "첫 2초에 무엇이 궁금한가", "moments": [[완성본 초, "화면·말", "장치"], ...2개 이상]}"""
    f = e.get('fun')
    if not isinstance(f, dict): return '왜 재밌는지(fun) 없음 — 조회수는 이유가 아니다'
    if '재밌' not in f.get('why', '') and '끝까지' not in f.get('why', ''): return 'fun.why가 "이건 ~ 때문에 재밌다" 꼴이 아님'
    if len(f.get('hook', '')) < 6: return 'fun.hook(첫 2초에 무엇이 궁금한가) 없음'
    m = f.get('moments') or []
    if len(m) < 2 or any(len(x) < 3 or len(str(x[2])) < 2 for x in m): return 'fun.moments(완성본 초·화면·재미 장치) 2개 미만'


FUN_Q = ('hook2s', 'laugh_or_wow', 'edited', 'share', 'subs_natural', 'clean_screen', 'title_match')
def verify_fail(v, lang=None):
    """마지막 단계(SKILL.md '마지막 단계: 서브에이전트 검증'). 만든 쪽이 쓴 review.json은 전부 ok였다(12/06 via12·nm10~13).
    따로 띄운 검수 에이전트가 그 채널 시청자(ko·en·ja)가 되어 무엇을 노렸는지 모른 채 7문항 예/아니오를 적는다: <영상>.verify.json
    {"sha256", "reviewer": "<에이전트 id>", "viewer": "ko|en|ja", "answers": {7개 true/false}, "why_no": "..."}"""
    p = v + '.verify.json'
    if not os.path.exists(p): return '서브에이전트 검증(verify.json) 없음 — SKILL.md 마지막 단계'
    r = json.load(open(p))
    if r.get('sha256') != sha(v): return '서브에이전트 검증이 이 영상 것이 아님(다시 렌더함)'
    if not r.get('reviewer'): return '검증자(reviewer) 없음 — 만든 에이전트가 직접 쓰지 않는다'
    if lang and r.get('viewer') != lang: return f'검증자가 이 채널 시청자({lang})가 아님({r.get("viewer")})'
    a = r.get('answers') or {}
    no = [q for q in FUN_Q if a.get(q) is not True]
    if no: return '서브에이전트 검증 아니오: ' + ', '.join(no) + (' — ' + str(r.get('why_no', ''))[:80] if r.get('why_no') else '')

def overlap_fail(e):
    s = sorted((x.get('t0', x.get('a', x.get('src0'))), x.get('t1', x.get('b', x.get('src1'))), x.get('text'))
               for x in e.get('subs', []) if isinstance(x, dict))
    for p, q in zip(s, s[1:]):
        if q[0] < p[1] - .05: return f'자막 겹침: {p[2]} / {q[2]}'


def frames(v, n=16):
    d = dur(v); out = []
    for i in range(n):
        b = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{d * (i + .5) / n:.2f}', '-i', v, '-frames:v', '1', '-vf', 'scale=270:480,format=gray',
                            '-f', 'rawvideo', '-'], capture_output=True).stdout
        if len(b) == 270 * 480: out.append(np.frombuffer(b, np.uint8).reshape(480, 270).astype(float))
    return np.array(out)


def dur(v):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', v], capture_output=True, text=True).stdout)


def video_rows(a):
    """움직이는 줄(그 줄 가로의 절반 넘게 바뀜) = 영상 자리."""
    r = np.where((a.std(0) > 8).mean(1) > .5)[0]
    return (int(r[0]), int(r[-1]) + 1) if len(r) else (0, 0)


def picture_fail(a):
    y0, y1 = video_rows(a); out = []
    if (y1 - y0) / 480 < .4: out.append(f'영상 높이가 화면의 {(y1 - y0) / 4.8:.0f}%뿐(40% 미만)')
    top = np.median(a, 0)[:y0]
    if y0 > 15:
        bg = np.median(top[:, :4]); m = np.abs(top - bg) > 60
        cols = np.where(m.any(0))[0]
        if len(cols):
            l, r = cols[0] * 4, (269 - cols[-1]) * 4
            if abs(l - r) > 40: out.append(f'제목이 가운데가 아님(왼쪽 빈칸 {l}px, 오른쪽 {r}px)')
    return out


def faceless_runs(flags, step=.5, limit=1.0):
    """사람이 안 보이는 프레임이 limit초 이상 이어지는 구간 [(시작초, 끝초)]. flags[i]=그 프레임에 사람 있음."""
    out, i = [], 0
    while i < len(flags):
        if flags[i]: i += 1; continue
        j = i
        while j < len(flags) and not flags[j]: j += 1
        if (j - i) * step >= limit: out.append((round(i * step, 1), round(j * step, 1)))
        i = j
    return out


def faceless_fail(v, ep=None, step=.5):
    """12/06 RESCENE: 둘로 나뉜 화면을 가운데로 확대해 얼굴이 하나도 안 보이고 가운데 띠와 벽만 나옴("얼굴이 하나도 안 보임").
    영상 칸 안에서 사람(YOLO person)이 0인 프레임이 1초 이상 이어지면 실패. 동물·풍경 채널(an)과 에피소드의 "no_person_ok"는 예외."""
    name = os.path.basename(v).rsplit('.', 1)[0]
    if name.startswith('an') or (ep and ep.get('no_person_ok')): return None
    y0, y1 = video_rows(frames(v))
    if y1 - y0 < 40: return None
    Y0, Y1 = y0 * 4, y1 * 4
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', v, '-vf', f'fps={1 / step},crop=1080:{Y1 - Y0}:0:{Y0},scale=540:-2', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    h = (Y1 - Y0) // 2 // 2 * 2; n = len(b) // (540 * h * 3)
    if n == 0: return None
    import people_frame as pf
    m = pf.model(); flags = []
    for i in range(n):
        im = np.frombuffer(b, np.uint8, 540 * h * 3, i * 540 * h * 3).reshape(h, 540, 3)[..., ::-1]
        bx = m(im, classes=[0], conf=.1, verbose=False)[0].boxes
        # 헬멧 클로즈업은 신뢰도가 낮아도 상자가 크다(화면 12% 이상). 작은 오탐(벽·띠)은 .25 이상만 인정
        flags.append(any(float(c) >= .25 or float((x[2] - x[0]) * (x[3] - x[1])) >= .12 * 540 * h for c, x in zip(bx.conf, bx.xyxy)))
    runs = faceless_runs(flags, step)
    if runs: return '영상 칸에 사람이 안 보이는 구간: ' + ', '.join(f'{a}~{b}초' for a, b in runs[:5])


def hangul_hits(res, min_area=.004):
    """OCR 결과 [[글,신뢰도,x,y,w,h],..] 중 원본 한글 자막으로 볼 것: 한글 2자 이상, 영문·숫자가 섞이지 않음(우리 영어 자막·순위표 제외), 상자 넓이 min_area 이상."""
    import re
    out = []
    for t, c, x, y, w, h in res:
        if len(re.findall('[가-힣]', t)) >= 2 and not re.search('[A-Za-z0-9]', t) and w * h >= min_area: out.append(t)
    return out


def hangul_fail(v, ep=None, step=.5):
    """12/06 하키: 영어·일본 채널 영상에 원본 한글 자막("내기", "(앗...)")이 남음. 영상 칸을 0.5초마다 OCR(macOS Vision ko-KR)해서 한글이 보이면 실패.
    한국어 채널(ep lang ko)·"ko_text_ok" 에피소드는 예외."""
    name = os.path.basename(v).rsplit('.', 1)[0]
    lang = (ep or {}).get('lang') or ('ko' if '-ko-' in name or name.startswith('kp-ko') else 'en')
    if lang == 'ko' or (ep and ep.get('ko_text_ok')): return None
    y0, y1 = video_rows(frames(v))
    if y1 - y0 < 40: return None
    Y0, Y1 = y0 * 4, y1 * 4
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', v, '-vf', f'fps={1 / step},crop=1080:{Y1 - Y0}:0:{Y0}', d + '/f_%04d.png'], capture_output=True)
        fs = sorted(glob.glob(d + '/f_*.png'))
        if not fs: return None
        o = subprocess.run(['uv', 'run', '-q', '--no-project', '--with', 'pyobjc-framework-Vision', '--with', 'pyobjc-framework-Quartz', 'python',
                            os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ocr_ko.py')] + fs, capture_output=True, text=True)
        if o.returncode: return 'OCR 실행 실패: ' + o.stderr[-200:]
        res = json.loads(o.stdout)
    hits = [(round(i * step, 1), hangul_hits(res[f])) for i, f in enumerate(fs)]
    hits = [(t, h) for t, h in hits if h]
    if hits: return '영상에 원본 한글이 보임: ' + ', '.join(f'{t}초 "{h[0]}"' for t, h in hits[:6])


def sha(v):
    return hashlib.sha256(open(v, 'rb').read()).hexdigest()


def review_fail(v):
    p = v + '.review.json'
    if not os.path.exists(p): return '장면을 눈으로 본 기록(review.json) 없음'
    r = json.load(open(p))
    if r.get('sha256') != sha(v): return '본 기록이 이 영상 것이 아님(다시 렌더함)'
    if len(r.get('seen', [])) < 8 or any(len(x.get('what', '')) < 8 for x in r['seen']): return '장면 8곳 이상을 적지 않음'
    if len({x['what'] for x in r['seen']}) < len(r['seen']): return '같은 말을 복사해 적음'
    if any(x.get('ok') is not True for x in r['seen']): return '본 기록에 문제 장면이 있음'


def run(*c):
    return subprocess.run(c, capture_output=True, text=True)


def title_sub_fail(e, ep):
    """12/06 사용자 "마지막 미쳤다 말고 뭔가 너무 베끼는거같아서 … 영상마다 바꿔보는건": 제목 아래 한 줄은 참고 채널 문구 금지, 같은 채널 다른 편과 겹치기 금지."""
    t = (e.get('title_sub') or '').strip()
    if not t: return None
    if '마지막 미쳤다' in t: return f'title_sub "{t}"는 두더지 유머 문구 그대로(영상마다 다른 말로)'
    pre = re.match(r'(fr3|[a-z]+)', os.path.basename(ep)).group(1)
    for o in glob.glob(f'{os.path.dirname(ep)}/{pre}*.json'):
        if os.path.abspath(o) == os.path.abspath(ep): continue
        try: u = (json.load(open(o)).get('title_sub') or '').strip()
        except Exception: continue
        if u and u == t: return f'title_sub "{t}"가 {os.path.basename(o)}와 같음(영상마다 바꾼다)'
    return None


def check(v, ep=None, mix=None):
    f, name = [], os.path.basename(v).rsplit('.', 1)[0]
    ch = channel(name)
    if not ch: return [f'어느 채널인지 모름({name})']
    ep = ep or f'{REPO}/episodes/{name}.json'
    add = lambda x: f.append(x) if x else None
    if not os.path.exists(ep): add(f'설정 파일 없음: {ep}')
    else:
        e = json.load(open(ep))
        add(lang_fail(e, ch[1])); add(overlap_fail(e)); add(bgm_fail(e, name)); add(open_fail(e)); add(must_show_fail(e)); add(ref_cover_fail(e)); add(moments_fail(e)); add(arc_fail(e)); add(identity_fail(e)); add(edit_fail(e)); add(fun_fail(e)); add(title_sub_fail(e, ep))          # "외국인이보는거라며 근데왜 … 한국자막임 ?"
        if not re.search(r'https?://', json.dumps(e)): add('원본 링크 없음')
    s = run('ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', v).stdout.strip().strip(',')
    if s != '1080,1920': add(f'크기 {s}(1080x1920 아님)')
    f += picture_fail(frames(v))                                # "틀자마자 개최악", "가운데정렬"
    r = run('python3', f'{D}/layout_check.py', v)               # "가운데보다 좀 더 올리라고"
    if r.returncode: add('세로 배치: ' + '; '.join(l.strip() for l in r.stdout.splitlines() if 'FAIL 가' in l)[:160])
    import mix_check, level_out
    add(mix_check.check(v, mix or v + '.mix.json'))             # "비지엠왤케작음 ?", "왜 새로배경음악을까 ?"
    tp = level_out.true_peak(v); lo, hi = level_out.spread(v)   # "소리는 ?"
    if tp > -1: add(f'소리 최대 {tp:.1f}dBTP(-1 넘음)')
    if hi - lo > 9: add(f'장면별 소리 크기 차이 {hi - lo:.1f}dB(9 넘음)')
    make = os.path.exists(ep) and 'segments' in json.load(open(ep)) and not json.load(open(ep)).get('renderer')  # make_short.py 편만(cues.json)
    if make:                                                    # 효과음 하나하나·순위 전환·자막·배경음악 끊김
        r = run('python3', f'{D}/qa_short.py', v)
        if r.returncode: add('qa_short: ' + '; '.join(l.strip() for l in (r.stdout + r.stderr).splitlines() if '실패' in l)[:200])
        r = run('python3', f'{D}/sub_face.py', 'check', v)       # 12/05 "자막위치가 진짜너무병신" — 자막이 눈·코 위
        if r.returncode: add('자막이 얼굴 위: ' + r.stdout.strip().splitlines()[-1][:160])
    if os.path.exists(ep):                                      # 어느 렌더러든 컷은 문장 끝에서(12/05 "사람이 말을 하다가 말어", "항상 문장끝으로")
        r = run('python3', f'{D}/speech_snap.py', ep)
        if r.returncode: add('말 잘린 컷: ' + '; '.join(l.strip() for l in r.stdout.splitlines() if '한가운데' in l)[:200] + ' → speech_snap.py --fix')
    add(faceless_fail(v, json.load(open(ep)) if os.path.exists(ep) else None))   # 12/06 얼굴 없는 컷
    add(hangul_fail(v, json.load(open(ep)) if os.path.exists(ep) else None))   # 12/06 원본 한글 자막 남음
    add(review_fail(v))                                         # "보내기 전에 봐"
    add(verify_fail(v, ch[1]))                                     # 12/06 "개노잼", "왜 못 잡아"
    return f


def report(v, f):
    print(('GATE PASS ' if not f else 'GATE FAIL ') + os.path.basename(v)); [print('  -', x) for x in f]


def main():
    a = sys.argv[1:]; opt = lambda k: a[a.index(k) + 1] if k in a else None
    if a[0] == '--all':                                         # "확인하라고하면 다섯개다"
        bad = 0; have = set()
        for v in a[1:]:
            f = check(v); bad += bool(f); report(v, f); c = channel(os.path.basename(v)); have.add(c and c[0])
        miss = {c[0] for c in CH.values()} - have
        if miss: print('GATE FAIL 빠진 채널:', ', '.join(sorted(miss)))
        sys.exit(1 if bad or miss else 0)
    v = a[0]
    if '--sheet' in a:
        run('ffmpeg', '-v', 'error', '-y', '-i', v, '-vf', f'fps={16 / dur(v):.4f},scale=270:-1,tile=8x2', '-frames:v', '1', v + '.sheet.jpg')
        print(v + '.sheet.jpg', sha(v)); return
    f = check(v, opt('--ep'), opt('--mix')); report(v, f); sys.exit(1 if f else 0)


if __name__ == '__main__': main()
