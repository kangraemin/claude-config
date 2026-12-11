"""보내기 전 통합 검사. 렌더러와 상관없이 모든 편에 돈다. 하나라도 실패면 종료코드 1 → tg_send_video.sh가 안 보낸다.
쓰기: gate.py 영상 [--ep 에피소드.json] [--mix 기록]   /   gate.py --all 영상1 ... (다섯 채널이 다 있어야 통과)
      gate.py 영상 --sheet  → 눈으로 볼 장면판 <영상>.sheet.jpg (본 뒤 <영상.mp4>.review.json 작성 — 확장자 .mp4까지 붙인 이름)
검사마다 사용자 말을 옆에 적었다. 재미와 번역 자연스러움은 여기서 판정하지 못한다."""
import glob, hashlib, json, os, re, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fastvision   # 12/10 Vision OCR 동시 실행 + 그림 내용 기준 캐시
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
REPO = '/Users/ram/programming/vibecoding/쇼츠'
# 채널 이름(파일 앞글자) → (채널, 보는 사람 언어)
CH = {'kp': ('연예인', 'en'), 'ce': ('연예인', 'en'), 'dr': ('연예인', 'en'), 'an': ('동물', 'en'), 'fr3': ('외국인3', 'en'),
      'vb': ('해외바이럴', 'ko'), 'gp': ('해외바이럴', 'ko'), 'nm': ('국뽕', 'ko'), 'pm': ('국뽕', 'ko'), 'via': ('Viral in Asia', 'en'),
      'jp': ('일본 채널', 'ja'),  # 12/05 "한국 영상을 일본에도 내는 채널"
      'cp': ('요즘것들', 'ko'),
      'mb': ('요즘 뭐봄', 'ko'), 'mwobom': ('요즘 뭐봄', 'ko'),  # 12/09 mwobom-<이름> 도 요즘 뭐봄(기획안 편 이름)  # 12/08 mb<번호>-<이름> = 요즘 뭐봄 @mwobom-kr 감동 실화 편(mb20_build.py)
      'odm': ('오늘의 동물', 'ko'), 'animalkr': ('오늘의 동물', 'ko'), 'ak': ('오늘의 동물', 'ko'),
      'kdb': ('きょうのどうぶつ', 'ja'), 'animaljp': ('きょうのどうぶつ', 'ja'),
      'hp': ('Hola Perrito!', 'es'), 'animales': ('Hola Perrito!', 'es'),  # 12/12 스페인어(중남미) 동물 채널 @HolaPerrito-o3y(hp<번호>-<이름> 또는 기획안 animales-<이름>)  # 12/09 일본어 동물 채널 @kyou-no-doubutsu(kdb<번호>-<이름> 또는 기획안 animaljp-<이름>)
       # 12/09 한국어 동물 채널 @oneuldongmul(odm<번호>-<이름> 또는 기획안 animalkr-<이름>)
      'travel': ('짐싸는 날', 'ko'),  # 12/11 여행 꿀템 쇼핑 채널 @jimssaneunnal(travel-<주제>, scripts/build_itemguide.py)
      'cm': ('해외바이럴', 'ko')}  # 12/05 cp=쿠팡 파트너스 @yojeum-geotdeul, 12/06 cm=안녕! 치앙마이 포맷(실제↔선화, copy_chiangmai.py)


def channel(name):
    if name.startswith('test-'):  # 블라인드 시험 편(test-r<회차>-<원본id>): 채널은 편 JSON channel.name에서 읽는다
        try:
            n = json.load(open(f'{REPO}/episodes/{name}.json')).get('channel', {}).get('name', '')
        except Exception:
            n = ''
        return CH['kp'] if n == 'Idol Unscripted' else CH['via'] if n == 'Viral in Asia' else None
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


ES_WORDS = re.compile(r'[ñáéíóúü¡¿]|\b(el|la|los|las|un|una|unos|que|de|del|y|es|está|son|mi|tu|su|se|por|para|con|cuando|como|pero|muy|más|ya|lo|le|al|eso|esto|este|esta|perro|perrito|perros|gato|gatito|gatos|jaja\w*|guau|miau|oye|mira|hola|nunca|siempre|dueño|dueña)\b', re.I)
EN_WORDS = re.compile(r"\b(the|you|your|this|that|what|when|with|my|is|are|and|it's|don't|i'm|she|they|was|funny|cute|dog|cat|when)\b", re.I)


def lang_fail(e, lang):
    t = texts(e)
    if not t: return '화면 글을 하나도 못 찾음'
    bad = [x for x in t if re.search('[가-힣]', x)]
    if lang == 'en' and bad: return f'영어 채널인데 한글 {len(bad)}줄: {bad[0][:20]}'
    if lang == 'ko' and len(bad) < len(t) * .5: return '한국어 채널인데 한글이 절반도 안 됨'
    if lang == 'ja':
        if bad: return f'일본 채널인데 한글 {len(bad)}줄: {bad[0][:20]}'
        if sum(bool(re.search('[ぁ-んァ-ン]', x)) for x in t) < len(t) * .5: return '일본 채널인데 가나 글이 절반도 안 됨'
    if lang == 'es':  # 12/12 Hola Perrito!: 한글·가나·한자 한 줄도 안 되고, 영어 문장 줄도 안 되고, 절반 넘는 줄이 스페인어로 보여야 한다
        if bad: return f'스페인어 채널인데 한글 {len(bad)}줄: {bad[0][:20]}'
        cjk = [x for x in t if re.search('[ぁ-んァ-ン一-龥]', x)]
        if cjk: return f'스페인어 채널인데 일본어·한자 {len(cjk)}줄: {cjk[0][:20]}'
        en = [x for x in t if EN_WORDS.search(x) and not ES_WORDS.search(x)]
        if en: return f'스페인어 채널인데 영어 {len(en)}줄: {en[0][:20]}'
        if sum(bool(ES_WORDS.search(x)) for x in t) < len(t) * .5: return '스페인어 채널인데 스페인어 글이 절반도 안 됨'


BGM_LICENSES = ('CC BY 4.0', 'CC BY 3.0', 'CC0', 'CC0 1.0', 'Public Domain')


def bgm_fail(e, name):
    """12/05 "모든영상이 왜 bgm이 같냐": 곡은 episodes/assets/bgm.json 목록에서 분위기로 고르고, 같은 채널 최근 3편과 같으면 실패."""
    b = e.get('bgm')
    b = b.get('file') if isinstance(b, dict) else b
    if not b: return None
    pool = json.load(open(f'{REPO}/episodes/assets/bgm.json'))
    k = os.path.basename(b)
    if k not in pool: return f'배경음악 {k}가 bgm.json 목록에 없음(분위기·저작권 표기 없음)'
    if pool[k].get('banned'): return f'배경음악 {k}는 사용자가 쓰지 말라고 한 곡({pool[k]["banned"][:60]})'   # 12/09 Dreamer '앞으로 저 배경음쓰지마 개노잼'
    if pool[k].get('license') not in BGM_LICENSES and not pool[k].get('user_order'):   # user_order: 사용자가 콕 집어 '이 곡 써'라고 한 곡만(12/10 '슬픈거나 감동은 이걸로 bgm써', '스킬에 다 학습시켜놨더만')   # 12/10 Buttercup Content ID 전 세계 차단(jp-baby-laugh-rank): 라이선스 기록 있는 곡만
        return f'배경음악 {k}는 라이선스 기록(bgm.json license: CC BY·CC0·Public Domain)이 없는 곡 — Content ID 차단 위험(12/10 Buttercup 전 세계 차단)'
    if not e.get('bgm_why'): return '배경음악 고른 이유(bgm_why: 이 편 분위기 ↔ 곡 분위기) 없음'
    if e.get('bgm_user_pick') == k: return None   # 12/10 사용자가 고르기 사이트 '배경음악 바꾸기'에서 직접 고른 곡(fix.bgm → fix_fast.py): 같은 채널 반복 검사만 예외, 금지·라이선스·이유 검사는 위에서 그대로
    if pool[k].get('ref_fixed'): return None   # 참고 채널이 한 곡으로 고정한 포맷(치앙마이 Buttercup, 사용자 12/06) — 반복 검사 면제
    pre = re.match(r'(fr3|[a-z]+)', name).group(1)
    # 12/12 목소리 비교판(voice_compare_of: 원래 편 이름)은 원래 편과 목소리만 바꿔 나란히 듣는 판이라 같은 곡이 맞다. 원래 편만 비교에서 뺀다.
    base = e.get('voice_compare_of') if e.get('voice_dir') else None
    eps = [f for f in os.listdir(f'{REPO}/episodes') if f.endswith('.json') and re.match(r'(fr3|[a-z]+)', f).group(1) == pre and f[:-5] not in (name, base)]
    eps = sorted(eps, key=lambda f: os.path.getmtime(f'{REPO}/episodes/{f}'))[-5:]   # 12/07 재검토: 12/05 06:25 "모든 영상이 왜 bgm이 같냐"(monkeys 35회), 최근 5편 기준(나레이션-bgm-구분.md)
    for f in eps:
        o = json.load(open(f'{REPO}/episodes/{f}')).get('bgm')
        o = o.get('file') if isinstance(o, dict) else o
        if o and os.path.basename(o) == k: return f'배경음악 {k}가 같은 채널 최근 편 {f}와 같음'


def bgm_vocal_fail(e, total, pool=None):
    """12/11 사용자 "배경음악에서 노래가시작되는위치 … 정확하게스킬화해둬라 웃긴게 시작될때 보컬이시작되잖아".
    펀치(vocal_at, 없으면 arc 전 시작)가 있는 편은 곡의 보컬·드롭 입장(bgm.json vocal_in)이 펀치 ±0.3초에 들어와야 한다.
    근거: 드림필름 3편이 같은 곡 같은 보컬 입장(원곡 93.4초)을 곡 시작만 바꿔 본론 순간에 맞춤(docs/ref-dreamfilm/분석.md).
    꼭 빼야 하면 vocal_skip에 8자 이상 이유. bgm_resume(카드 뒤 곡 건너뛰기)은 카드 앞 구간만 본다."""
    b = e.get('bgm'); b = b.get('file') if isinstance(b, dict) else b
    if not b: return None
    import mix_check
    at = mix_check.punch_of(e)
    if at is None: return None
    if len(str(e.get('vocal_skip', ''))) >= 8: return None
    pool = pool if pool is not None else json.load(open(f'{REPO}/episodes/assets/bgm.json'))
    info = pool.get(os.path.basename(b)) or {}
    vi = info.get('vocal_in')
    if not vi: return f'배경음악 {os.path.basename(b)}의 보컬·드롭 시작(vocal_in)이 bgm.json에 없음 — bgm_vocal.py <곡> --write로 잰다'
    start = float(e['bgm_start']) if e.get('bgm_start') is not None else (mix_check.vocal_plan(e, info, total) or {}).get('start', 0.0)
    landed = [round(v - start, 2) for v in vi if -0.5 <= v - start <= total]
    if any(abs(x - at) <= mix_check.VOCAL_TOL for x in landed): return None
    near = min(landed, key=lambda x: abs(x - at)) if landed else None
    return (f'펀치 {at:.2f}초에 곡 {info.get("vocal_kind", "보컬")}이 안 들어옴(곡 {start:.2f}초부터 → 입장 {near}초) — '
            f'bgm_start를 빼고 make_short가 vocal_at으로 거꾸로 잡게 하거나 bgm_start = 곡 입장 초 − 펀치 초')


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
NO_FAIL_Q = ('share',)   # 사용자 12/10 "소재가 약한 건 내가 보고 판단할테니까 더이상 건들지마" — share(소재 세기)는 묻고 기록만 하고 탈락 사유로 세지 않는다
VERIFY_JUDGES = 3   # 12/07 같은 화면 재판정이 흔들림(ITZY 편) → 판정자 3명 다수결
NATION = {'ko': '한국', 'en': '영어권', 'ja': '일본', 'es': '스페인어권'}
LEDGER = os.environ.get('SHORTS_VERIFY_LEDGER') or os.path.expanduser('~/.cache/shorts-verify-ledger.jsonl')


RANK_HOOK_SINCE = '2026-12-09T13:45:00+09:00'   # 이 시각부터 순위 편 hook2s 문항에 '미리보기 없이 바로 시작' 규칙을 붙인다(사용자 12/09 "그냥 바로 54321")
RANK_HOOK_Q = ('hook2s: 첫 2초에 계속 볼 이유가 있나? 이 편은 순위 편이라 미리보기 없이 가장 낮은 순위 장면으로 바로 시작하는 것이 채널 규칙이다. '
               '맨 앞에 다른 순위 장면 미리보기·예고가 있으면 아니오. 첫 순위 장면 자체가 볼 만하면 예.')


def _rank_video(video):
    try: e = json.load(open(f'{REPO}/episodes/{os.path.basename(str(video)).rsplit(".", 1)[0]}.json'))
    except Exception: return False
    return rank_ep(e)[0]


CLEAN_SINCE = '2026-12-09T15:55:00+09:00'   # 이 시각부터 clean_screen 문항: 원본에 원래 박힌 글자·워터마크는 괜찮다(사용자 12/09 "원본 영어 글자 있는 건 괜찮지 않아?")
CLEAN_Q_OLD = 'clean_screen: 자막이 얼굴을 안 가리고, 다른 나라 글자·남의 워터마크가 안 남았나?'
CLEAN_Q = 'clean_screen: 우리 자막·순위 목록이 얼굴을 안 가리고, 우리 글자가 원본 글자와 겹치거나 그 밑으로 비치지 않고, 흐림 얼룩이 없나? (원본에 원래 박힌 글자·워터마크는 괜찮다)'


def _before_rank_hook(t, since=RANK_HOOK_SINCE):
    from datetime import datetime
    try: a, b = datetime.fromisoformat(str(t)), datetime.fromisoformat(since)
    except Exception: return False
    if a.tzinfo is None: a = a.replace(tzinfo=b.tzinfo)
    return a < b


JUDGE1209_SINCE = '2026-12-09T22:20:00+09:00'   # 이 시각부터 share·title_match 문항에 사이트 수정 요청 중 기계로 못 재는 것(소재 노잼·분량·한쪽 쏠림·끝까지·제목)을 붙인다
SHARE_Q = 'share: 친구에게 보내고 싶나? (뻔한 리액션 모음·노잼 소재, 내용이 너무 적음, 같은 종류만 반복(예: 전부 남자)이면 아니오)'   # 12/09 "좆노잼이야 이딴거가져오지마", "뒤에 좀 더 내용싣자", "내용이 더있어야할거같애 전부 남자자나"
TITLE_Q = 'title_match: 제목이 영상 내용(예: 아기 웃음 편에 집수리 실패 제목 금지)과 맞고, 약속한 답·반전·결말이 끝까지 나오나(말·장면이 끝나기 전에 끊기면 아니오)?'   # 12/09 "이게왜집수리실패임", "제목이 왜 저따구", "끝까지안나오자나", "끝에끊겨"


def verify_prompt(viewer, video, sheet, title, ref_sheet=None, legacy=False, at=None):
    """검수자에게 주는 지시문 전문. 이 함수가 만든 글과 verify.json의 judge.prompt가 한 글자라도 다르면 gate가 막는다.
    12/07 ITZY 편에서 검증 질문에 예외 문구를 덧붙여 통과시킨 일이 있었다 → 질문을 손대면 prompt 불일치로 실패."""
    n = NATION.get(viewer, viewer)
    ref = f'\n참고 쇼츠 장면판 <{ref_sheet}>(이 편이 닮아야 할 기준)' if ref_sheet else ''
    q = ['hook2s: 첫 2초에 계속 볼 이유가 있나?', 'laugh_or_wow: 웃기거나 놀랍거나 뭉클한 순간이 실제로 있나?',
         'edited: 원본을 길게 그대로 붙인 게 아니라 필요한 순간만 골라 짰나?', 'share: 친구에게 보내고 싶나?',
         f'subs_natural: 자막이 {n} 원어민에게 자연스럽고 말한 내용과 맞나?',
         CLEAN_Q_OLD if (legacy or (at and _before_rank_hook(at, CLEAN_SINCE))) else CLEAN_Q, 'title_match: 제목이 약속한 답·반전이 영상에 나오나?']
    if not legacy and not (at and _before_rank_hook(at, JUDGE1209_SINCE)): q[3], q[6] = SHARE_Q, TITLE_Q
    if not legacy and not (at and _before_rank_hook(at)) and _rank_video(video): q[0] = RANK_HOOK_Q   # 순위 편: 판정자가 미리보기를 요구하지 않게(12/09 combo6 'hook2s' 탈락 뒤 미리보기를 넣던 원인)
    if ref_sheet: q.append('vs_ref: 우리 편이 참고 쇼츠만큼 볼 만한가?')
    return (f'너는 {n} 사람이고 유튜브 쇼츠를 매일 넘겨 본다. 재미없으면 1초 만에 넘긴다. 이 영상을 만든 사람이 아니다.\n'
            f'영상 <{video}>, 우리 편 장면판 <{sheet}>, 제목 "{title}"{ref}\n'
            '제목 밑 원본 출처 한 줄(원본 채널 이름)은 채널 규칙으로 꼭 넣는 것이라 남의 워터마크로 보지 않는다.\n'
            '아래에 예/아니오로만 답하고, 아니오면 이유 한 줄.\n' + '\n'.join(q) + '\n점수는 매기지 않는다. 애매하면 아니오.')


def _ledger(p=None):
    try: return [json.loads(l) for l in open(p or LEDGER) if l.strip()]
    except OSError: return []


def sheet_rec(mp4, sheet):
    """장면판을 어느 mp4로 만들었는지 해시를 옆에 남긴다(<장면판>.rec.json). 우리 장면판을 참고 자리에 넣는 우회를 막는다(12/07 검수 4)."""
    json.dump(dict(mp4_sha256=sha(mp4), sheet_sha256=sha(sheet)), open(sheet + '.rec.json', 'w'))


def _sheet_bad(sheet, mp4sha, what):
    try: rec = json.load(open(sheet + '.rec.json'))
    except Exception: return f'{what} 장면판 제작 기록(.rec.json) 없음 — gate.py 영상 --sheet로 만든 장면판만 쓴다'
    if rec.get('mp4_sha256') != mp4sha: return f'{what} 장면판이 그 영상으로 만든 것이 아님(다른 영상의 장면판)'
    if rec.get('sheet_sha256') != sha(sheet): return f'{what} 장면판 파일이 만든 뒤 바뀜'


DUB_SNAP, DUB_GAP, DUB_MIN, DUB_MAX = .15, .3, .4, 2.0
def dub_sync_fail(e):
    """속마음 더빙형(variation.subs == 'dub') 자막·효과음 맞물림. 참고 DZhUK7c21xM(EARTH GIRL 105만, 사용자 12/09 "자막 타이밍, 효과음, 자막 위치, 나레이션 타이밍 등 아주 좋음") 실측:
    자막 21개가 빈틈 없이 이어지고(다음 자막이 뜰 때까지 남음) 한 줄 0.4~1.2초, 효과음 4개(3.85·4.56·11.6·13.68초)는 모두 자막이 뜨는 순간·컷과 0.15초 안.
    효과음이 자막·컷과 따로 놀거나, 자막 사이가 0.3초 넘게 비거나, 한 줄이 0.4초 미만·2초 넘으면 실패. 쇼츠 레포 docs/ref-earthgirl/분석.md."""
    v = e.get('variation')
    if not isinstance(v, dict) or v.get('subs') != 'dub': return None  # variation은 보통 문자열(형식 설명) — dict일 때만 더빙형
    s = sorted((float(x['t0']), float(x['t1']), str(x.get('text', ''))) for x in e.get('subs', []) if isinstance(x, dict) and 't0' in x)
    if not s: return '더빙형인데 자막(t0·t1)이 없음'
    for a, b, tx in s:
        if not DUB_MIN <= b - a <= DUB_MAX + 1e-6: return f'자막 "{tx[:12]}" {b - a:.2f}초 — 더빙형은 한 줄 {DUB_MIN}~{DUB_MAX}초(참고 0.5~1.2초, 길면 둘로 나눈다)'
    for p, q in zip(s, s[1:]):
        if q[0] - p[1] > DUB_GAP: return f'자막 빈틈 {p[1]:.2f}~{q[0]:.2f}초 — 더빙형은 다음 자막이 뜰 때까지 앞 자막을 남긴다(참고 빈틈 0)'
    cuts, t = [], 0.0
    for g in e.get('segments') or []:
        if isinstance(g.get('src'), list): cuts.append(round(t, 3)); t += (g['src'][1] - g['src'][0]) / g.get('speed', 1)   # build_dub speed(슬로) 반영
    marks = [a for a, _, _ in s] + cuts
    for x in e.get('sfx') or []:
        tt = float(x['t'])
        if min(abs(tt - m) for m in marks) > DUB_SNAP: return f'효과음 {os.path.basename(str(x.get("file", "")))} {tt:.2f}초가 자막이 뜨는 순간·컷과 {DUB_SNAP}초 넘게 어긋남(참고 효과음은 모두 자막·컷에 붙음)'
    return None


def title_text(e):
    t = e.get('title')
    return ' '.join(map(str, t)) if isinstance(t, list) else str(t or '')


def verify_fail(v, lang=None, need_ref=False, title=None, blind_ref=None):
    """마지막 단계(SKILL.md '마지막 단계: 서브에이전트 검증'). 만든 쪽이 쓴 review.json은 전부 ok였다(12/06 via12·nm10~13).
    12/07 개편: 판정자 3명(각자 새 서브에이전트)이 7문항(+참고가 있으면 vs_ref)을 예/아니오로 답하고 문항마다 다수결(2/3)로 본다.
    <영상>.verify.json = {"sha256","viewer","video","sheet","ref_sheet","ref_mp4","ref_mp4_sha256","title",
      "judges":[{"reviewer","judged_at","prompt","answers":{..},"why_no":{문항:한 줄},"transcript":판정자 응답 원문 파일,"transcript_sha256"}]}
    금지(12/07 ITZY 편에서 실제로 일어남): 지난 판정 답을 해시만 맞춰 재사용, 질문에 예외 문구를 더해 통과.
    블라인드 시험(blind_ref=참고 mp4): 만든 편 JSON에 참고가 없어도 vs_ref를 강제한다."""
    p = v + '.verify.json'
    if not os.path.exists(p): return '서브에이전트 검증(verify.json) 없음 — SKILL.md 마지막 단계'
    r = json.load(open(p))
    if r.get('sha256') != sha(v): return '서브에이전트 검증이 이 영상 것이 아님(다시 렌더함)'
    if os.path.abspath(str(r.get('video'))) != os.path.abspath(v): return 'verify.json의 video가 실제 영상 경로와 다름'
    if title is not None and r.get('title') != title: return 'verify.json의 title이 편 JSON 제목과 다름'
    if lang and r.get('viewer') != lang: return f'검증자가 이 채널 시청자({lang})가 아님({r.get("viewer")})'
    need_ref = need_ref or bool(blind_ref)
    J = r.get('judges') or []
    if len(J) < VERIFY_JUDGES: return f'판정자 {len(J)}명(최소 {VERIFY_JUDGES}명 다수결) — 흔들림을 줄이려 3명이 각자 판정한다'
    ids = [j.get('reviewer') for j in J]
    if not all(ids) or len(set(ids)) != len(ids): return '판정자(reviewer) 없음·중복 — 만든 에이전트가 직접 쓰지 않고, 판정자마다 새 서브에이전트'
    ref = r.get('ref_sheet') if (need_ref or r.get('ref_sheet')) else None
    if need_ref:
        if not (ref and os.path.exists(ref)): return '참고 쇼츠가 있는 편(또는 블라인드 시험)인데 참고 장면판(ref_sheet) 없음 — vs_ref 필수(gate.py 참고.mp4 --sheet)'
        rm = r.get('ref_mp4')
        if not (rm and os.path.exists(rm)) or r.get('ref_mp4_sha256') != sha(rm): return '참고 mp4(ref_mp4)와 해시(ref_mp4_sha256)가 없거나 안 맞음'
        if blind_ref and sha(blind_ref) != r['ref_mp4_sha256']: return '판정에 쓴 참고 mp4가 이 시험의 참고(--blind-ref)와 다름'
        if r['ref_mp4_sha256'] == sha(v) or os.path.abspath(ref) == os.path.abspath(r.get('sheet') or ''): return '우리 영상·장면판을 참고 자리에 넣음'
        m = _sheet_bad(ref, r['ref_mp4_sha256'], '참고')
        if m: return m
    m = _sheet_bad(r.get('sheet') or '', sha(v), '우리')
    if m: return m
    want = verify_prompt(r.get('viewer'), r.get('video'), r.get('sheet'), r.get('title'), ref)
    # 문항을 바꾸기 전에 끝난 판정은 그 판정 시각의 문구를 인정한다(RANK_HOOK_SINCE 순위 hook2s, CLEAN_SINCE clean_screen)
    at_ok = lambda j: j.get('judged_at') and j.get('prompt') == verify_prompt(r.get('viewer'), r.get('video'), r.get('sheet'), r.get('title'), ref, at=j.get('judged_at'))
    if any(j.get('prompt') != want and not at_ok(j) for j in J): return '검수 지시문이 규정 문구와 다름 — 질문에 예외 문구를 더하거나 고치지 않는다(gate.py --verify-prompt 출력 그대로)'
    vt = os.path.getmtime(v)
    from datetime import datetime
    seen = set()
    for j in J:
        try: jt = datetime.fromisoformat(str(j.get('judged_at'))).timestamp()
        except Exception: return f'판정 시각(judged_at) 없음/형식 틀림: {j.get("reviewer")}'
        if jt < vt - 1: return f'판정 시각이 영상 렌더보다 앞섬({j.get("reviewer")}) — 지난 판정을 재사용하지 않는다'
        tp = j.get('transcript')
        if not tp or not os.path.exists(tp): return f'판정자 {j.get("reviewer")}의 판정 원문 파일(transcript) 없음 — 서브에이전트가 직접 쓴 응답 원문을 저장한다'
        if j.get('transcript_sha256') != sha(tp): return f'판정 원문 해시가 안 맞음({j.get("reviewer")}) — 손으로 고친 판정'
        if os.path.getmtime(tp) < vt - 1 or abs(os.path.getmtime(tp) - jt) > 600: return f'판정 원문 파일 시각이 렌더보다 앞서거나 judged_at과 10분 넘게 어긋남({j.get("reviewer")})'
        txt = open(tp, errors='ignore').read()
        if str(j.get('reviewer')) not in txt or any(q not in txt for q in FUN_Q): return f'판정 원문에 판정자 id·7문항이 안 보임({j.get("reviewer")}) — 원문이 아님'
        seen.add(j['transcript_sha256'])
    if len(seen) != len(J): return '판정 원문이 같은 파일 — 판정자마다 따로'
    qs = FUN_Q + (('vs_ref',) if ref else ())
    for j in J:
        a = j.get('answers') or {}
        if any(not isinstance(a.get(q), bool) for q in qs): return f'판정자 {j.get("reviewer")} 답에 빠진 문항'
        w = j.get('why_no') or {}
        if any(a[q] is False and len(str(w.get(q, '')).strip()) < 4 for q in qs): return f'판정자 {j.get("reviewer")}의 아니오에 이유 한 줄 없음'
    s = r['sha256']; lp = v + '.verify.ledger'
    L, LL = _ledger(), _ledger(lp)
    if any(set(ids) & set(x.get('judges', [])) and x.get('sha256') != s for x in L): return '다른 영상의 판정자 id를 재사용함 — 지난 판정 답을 해시만 맞춰 쓰지 않는다'
    mine = lambda X: sorted(json.dumps(x, sort_keys=True) for x in X if x.get('sha256') == s)
    if mine(L) != mine(LL): return '판정 장부(영상 옆 .verify.ledger)와 전역 장부가 어긋남 — 장부를 지우거나 고치지 않는다'
    no = [q for q in qs if q not in NO_FAIL_Q and sum(j['answers'][q] for j in J) < len(J) // 2 + 1]
    old = [x for x in LL if x.get('sha256') == s and set(x.get('judges', [])) != set(ids)]
    if old and any(not x.get('pass') for x in old): return '같은 영상을 판정자만 바꿔 다시 판정함 — 떨어지면 고쳐서 다시 렌더(해시가 바뀜)한 뒤 새로 판정'
    if not any(set(x.get('judges', [])) == set(ids) for x in LL):
        rec = json.dumps(dict(sha256=s, judges=ids, **{'pass': not no}), ensure_ascii=False, sort_keys=True) + '\n'
        try:
            os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
            open(LEDGER, 'a').write(rec); open(lp, 'a').write(rec)
        except OSError as x: return f'판정 장부를 쓰지 못함({x}) — 장부 없이는 통과 못 함'
    if no: return '서브에이전트 다수결 아니오: ' + ', '.join(no) + ' — ' + ' / '.join(str((j.get('why_no') or {}).get(q, ''))[:50] for q in no[:2] for j in J if (j.get('why_no') or {}).get(q))[:120]


def overlap_fail(e):
    s = sorted((x.get('t0', x.get('a', x.get('src0'))), x.get('t1', x.get('b', x.get('src1'))), x.get('text'))
               for x in e.get('subs', []) if isinstance(x, dict))
    for p, q in zip(s, s[1:]):
        if q[0] < p[1] - .05: return f'자막 겹침: {p[2]} / {q[2]}'


# 12/10 속도 개선: 같은 영상 같은 프레임을 검사마다 다시 뽑지 않는다(한 gate 안에서 frames()를 3번 불렀다) — 파일 크기·수정 시각까지 같을 때만 다시 씀.
# 여러 장은 ffmpeg를 동시에 띄워 뽑는다(-ss를 -i 앞에 둔 빠른 탐색 그대로라 뽑히는 프레임은 같다). FF_THREADS: 동시에 여럿 띄울 때 ffmpeg 하나가 코어를 다 잡지 않게.
_MEMO = {}
FF_THREADS = ['-threads', '2']


def _memo(key, v, fn):
    st = os.stat(v); k = (key, os.path.abspath(v), st.st_size, st.st_mtime_ns)
    if k not in _MEMO: _MEMO[k] = fn()
    return _MEMO[k]


def pmap(fn, xs, workers=None):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(workers or min(8, os.cpu_count() or 4)) as ex: return list(ex.map(fn, xs))


def grab_raw(v, times, vf, size):
    """times초마다 한 장씩 rawvideo 바이트(길이가 size가 아니면 None). 12/10 영상 한 번 디코드로 전부 뽑고 sha 기준 캐시(framegrab.py) — 안 되면 아래 예전 방식."""
    import framegrab
    u = sorted(set(times), key=float)
    try: got = framegrab.raw(v, u, vf, size) if [float(x) for x in u] == sorted(float(x) for x in u) and len({float(x) for x in u}) == len(u) else None
    except Exception: got = None
    if got is not None:
        m = dict(zip(u, got)); return [m[t] for t in times]
    def one(t):
        b = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', *FF_THREADS, '-ss', t, '-i', v, '-frames:v', '1', '-vf', vf, '-f', 'rawvideo', '-'], capture_output=True).stdout
        return b if len(b) == size else None
    return pmap(one, times)


def frames(v, n=16):
    def go():
        d = dur(v)
        bs = grab_raw(v, [f'{d * (i + .5) / n:.2f}' for i in range(n)], 'scale=270:480,format=gray', 270 * 480)
        return np.array([np.frombuffer(b, np.uint8).reshape(480, 270).astype(float) for b in bs if b is not None])
    return _memo(('frames', n), v, go)


def dur(v):
    return _memo('dur', v, lambda: float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', v], capture_output=True, text=True).stdout))


# 12/11 영상 높이 실패선: 편 전체는 picture_fail 40%. 순위·아이돌·춤 편은 req_checks.scene_height_fail이 장면 종류별로 본다(춤 45%·말 60%).
#   옛 순위 편 70% 한 줄은 춤 편 people_cut(몸 전체를 넓게)과 서로 막아 어떤 판도 못 지나갔다 — 사용자 12/10 "춤추는건보여야지"와 12/11 "갑갑해보이는데"를 같이 지키는 선(SKILL 영상 크기 표: 실패 40%·목표 60%).
#   people_cut(req_checks)은 주인공만 본다: 춤은 가장 큰 사람과 같은 줄 댄서, 말은 말하는 사람. 구경꾼·관객이 끝에 잘린 건 실패가 아니다(12/11 메인 지시).
#   클로즈업(양끝 닿음·폭 90%↑)과 원본 화면 끝에 선 사람(cx 0·1, wide 1)도 잘린 게 아니다.
SHARP_MIN = 2.5    # 줄 선명도(라플라시안 절댓값, 가로 중앙값) 하한. 12/11 실측: 흐림 채움 줄 0.7~2.0, 실제 영상 줄 2.5~40(편 12개)
SHARP_GAP = 30     # 영상 안 평평한 줄(검은 자막 상자·하늘)을 이어 붙일 최대 틈(480 기준 줄 수 = 120px)


def video_rows(a):
    """영상 자리 = 움직이면서(그 줄 가로의 절반 넘게 바뀜) 선명한 줄이 가장 길게 이어진 칸.
    12/11 사용자 캡처(iu20 3위 "Daaad!"): 영상이 화면 19% 띠인데 위아래 흐림 채움도 같은 영상이라 움직여서 화면 전체가 영상으로 잡혀 40% 검사를 통과했다.
    흐림 채움(boxblur)은 선명도가 낮아 빠진다."""
    if not len(a): return (0, 0)
    a = np.asarray(a, float)
    mov = (a.std(0) > 8).mean(1) > .5
    lap = np.abs(4 * a[:, 1:-1, 1:-1] - a[:, :-2, 1:-1] - a[:, 2:, 1:-1] - a[:, 1:-1, :-2] - a[:, 1:-1, 2:])
    sharp = np.zeros(a.shape[1], bool); sharp[1:-1] = np.median(lap.mean(0), 1) >= SHARP_MIN
    r = np.where(mov & sharp)[0]
    if not len(r): return (0, 0)
    runs, s = [], r[0]
    for p, q in zip(r, r[1:]):
        if q - p > SHARP_GAP: runs.append((s, p)); s = q
    runs.append((s, r[-1]))
    y0, y1 = max(runs, key=lambda x: x[1] - x[0])
    return int(y0), int(y1) + 1


def picture_fail(a):
    y0, y1 = video_rows(a); out = []
    if (y1 - y0) / 480 < .4: out.append(f'영상 높이가 화면의 {(y1 - y0) / 4.8:.0f}%뿐(40% 미만, 흐림 채움은 영상으로 안 셈)')
    mv = np.where((a.std(0) > 8).mean(1) > .5)[0]   # 제목 띠 = 처음 움직이는 줄(흐림 채움 포함) 위. 선명한 칸 위로 재면 흐림 채움까지 제목으로 읽는다
    y0 = int(mv[0]) if len(mv) else y0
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
    if lang == 'ko': return None
    ok = bool(ep and ep.get('ko_text_ok'))   # 12/07 산 일본어 편: ko_text_ok로 내보낸 한글 자막을 판정자 3명이 모두 clean_screen 아니오 → 잠깐 보이는 간판·상품 글자만 허용(장면 15% 이하)
    y0, y1 = video_rows(frames(v))
    if y1 - y0 < 40: return None
    Y0, Y1 = y0 * 4, y1 * 4
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', v, '-vf', f'fps={1 / step},crop=1080:{Y1 - Y0}:0:{Y0}', d + '/f_%04d.png'], capture_output=True)
        fs = sorted(glob.glob(d + '/f_*.png'))
        if not fs: return None
        o = fastvision.run('ocr_ko.py', fs)
        if o.returncode: return 'OCR 실행 실패: ' + o.stderr[-200:]
        res = json.loads(o.stdout)
    hits = [(round(i * step, 1), hangul_hits(res[f])) for i, f in enumerate(fs)]
    n = len(hits); hits = [(t, h) for t, h in hits if h]
    if ok and len(hits) <= .15 * n: return None
    if ok: return f'ko_text_ok여도 한글이 장면 {len(hits) / n:.0%}에 보임(15% 넘음, 한글 자막 없는 구간이나 우리 자막 칸으로 덮기): ' + ', '.join(f'{t}초 "{h[0]}"' for t, h in hits[:4])
    if hits: return '영상에 원본 한글이 보임: ' + ', '.join(f'{t}초 "{h[0]}"' for t, h in hits[:6])


def sha(v):
    return hashlib.sha256(open(v, 'rb').read()).hexdigest()


def review_fail(v):
    p = v + '.review.json'
    if not os.path.exists(p): return f'장면을 눈으로 본 기록 없음: {os.path.basename(p)}(.mp4까지 붙인 이름)'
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
    # 12/07 재검토(웃음배달-제목줄-반복.md, vb11~vb14·사용자 12/06): 같은 채널 최근 10편과 3어절 이상 겹쳐도 같은 줄로 본다
    words = lambda x: set(re.sub(r'[^\w\s가-힣]', ' ', x).lower().split())
    recent = sorted((o for o in glob.glob(f'{os.path.dirname(ep)}/{pre}*.json') if os.path.abspath(o) != os.path.abspath(ep)), key=os.path.getmtime)[-10:]
    for o in recent:
        try: u = (json.load(open(o)).get('title_sub') or '').strip()
        except Exception: continue
        if u and len(words(u) & words(t)) >= 3: return f'title_sub "{t}"가 최근 편 {os.path.basename(o)}의 "{u}"와 3어절 이상 겹침(영상마다 바꾼다)'
    return None


# ===== 12/07 지적 재검토 반영(docs/지적-재검토/*.md '스킬 규칙 제안') =====
CUT_MAX, CUT_MIN_N = 8, 8   # nm10~13 v1, 사용자 12/06 02:55. 근거가 있는 채널(nm 국뽕)에만 건다
def cut_fail(e, name):
    """nm10~13 v1(방송을 구간 3개 8·15·32초로 통째 자름) 사용자 12/06 02:55: 컷 길이 상한 8초, 컷 수 하한 8개. 근거가 국뽕(nm) 편뿐이라 nm에만 건다."""
    if not name.startswith(('nm', 'pm')): return None   # pm = 기획안 놀람민국 편(12/11)
    g = spans(e)
    if not g: return None
    L = [b - a for a, b in g]
    if len(L) < CUT_MIN_N: return f'컷 {len(L)}개({CUT_MIN_N}개 미만) — 재밌는 순간만 더 잘게 골라 이어 붙인다(nm10~13)'
    if max(L) > CUT_MAX + .5: return f'컷 {max(L):.1f}초({CUT_MAX}초 넘음) — 한 컷 {CUT_MAX}초 안으로(nm10~13)'   # 말 끝 맞춤(speech_snap)으로 늘어난 0.5초는 봐준다


MOMENT_KINDS = ('웃김', '반전', '놀람')   # moments.csv kind. via4 신칸센 12/05 16:10
FUN_MIN = 3
def fun_kind_fail(e):
    """via4 신칸센(12/05 16:10): 웃김·놀람이 터지는 초를 못 적는 소재는 버린다. moments.csv에 kind 웃김·반전·놀람 순간이 3개 미만이면 거부.
    기록이 없는(틱톡·짧은 클립) 편은 fun.moments가 3개 이상이어야 한다(via1 홍보 영상 12/05: 재밌는 순간 부족하면 만들지 않는다)."""
    if rank_ep(e)[0] or e.get('transition'): return None   # 순위·모음 편은 면제(근거가 nm·vb15뿐, 12/07 검수 6)
    import moments
    url = moments.source_url(e)
    rows = moments.moments(moments.vid(url)) if url else []
    if rows:
        n = sum(any(k in (r.get('kind') or '') for k in MOMENT_KINDS) for r in rows)
        if n < FUN_MIN: return f'원본 {moments.vid(url)}에 kind 웃김·반전·놀람 순간이 {n}개({FUN_MIN}개 미만) — 소재를 버리고 다른 원본을 찾는다(moments.py add --kind)'
    elif len((e.get('fun') or {}).get('moments') or []) < FUN_MIN: return f'재밌는 순간(fun.moments)이 {FUN_MIN}개 미만 — 소재를 버린다'


NO_ANSWER_OK = ('순위', '모음', '무대', '직캠')   # 약속한 결말이 없는 편: 순위·모음·무대(직캠). 12/07 검수 6
def fun_order_fail(e, d):
    """재미 구성(12/07 재검토 nm10~13·vb15): 터지는 순간이 첫 2초에 있고(vb15 hook2s), 마지막 컷은 제목이 약속한 정답·결말 대사(nm10~13 12/06 02:55).
    fun.moments 중 완성본 2초 이내 시작이 있어야 하고, fun.answer=[완성본 초, "정답·결말 대사"]가 마지막 3초 안이어야 한다.
    제목이 약속한 결말이 없는 편은 fun.no_answer="이유"로 적는다."""
    if rank_ep(e)[0] or e.get('transition'): return None   # 순위·모음 편은 면제. 순위 편은 미리보기 없이 가장 낮은 순위가 곧 시작이라 첫 2초 '터지는 순간'을 요구하지 않는다(사용자 12/09 "그냥 바로 54321", rank_ep: rank 키·구간 rank·type A·제목 TOP N)
    f = e.get('fun')
    if not isinstance(f, dict): return None    # fun_fail이 따로 막는다
    try: first = min(float(x[0]) for x in f.get('moments') or [])
    except Exception: return 'fun.moments 시각을 못 읽음'
    if first > 2.0: return f'터지는 순간이 {first:.1f}초에 처음 나옴 — 첫 2초에 둔다(원본 순서대로 깔지 않는다)'
    ans = f.get('answer')
    if ans is None:
        na = str(f.get('no_answer', ''))
        return None if any(k in na for k in NO_ANSWER_OK) else f'fun.answer([초, "정답·결말 대사"]) 없음 — 마지막 컷은 제목이 약속한 정답. 결말이 없는 편은 fun.no_answer에 허용 사유({"·".join(NO_ANSWER_OK)}) 중 하나를 쓴다'
    try: t = float(ans[0])
    except Exception: return 'fun.answer 형식은 [완성본 초, "대사"]'
    if t < d - 3.0: return f'정답·결말 대사가 {t:.1f}초(영상 {d:.1f}초) — 마지막 3초 안에 둔다'


# ===== 12/09 포맷 O 끊고 한 방(참고 juysT_dmkKA·NpkcydqDF30·50-7GIdLr3g·Q_dNUPfD75k, 쇼츠 레포 docs/ref-juys/분석.md) =====
BREAK_LEN = {'card': (1.0, 2.5), 'still': (2.0, 3.2), 'freeze': (0.4, 1.0)}   # 참고 실측: 카드 1.17·1.96초, 사진 0.89~3.07초(12/10 husky 36 "사진들이 중간에나오는게 너무 짧아"·44 "최소 2초"로 사진 하한 2초), 정지 0.6초
FLASH_LEN = (0.15, 0.4)   # 흰 번쩍 0.27초 두 번
O_DUR = (10, 40)          # 참고 11.4~35.5초
def break_fail(e):
    """포맷 O(type "O" 또는 구간에 card·still·freeze)는 한 방 순간에 화면을 끊는다.
    - type O인데 끊기가 없으면 실패. 끊기 없이 노래·속마음 괄호만으로 가는 편(참고 50-7GIdLr3g형)은 no_break에 이유를 적는다.
    - 끊기 길이: 카드 1.0~2.5초, 사진 2.0~3.2초(12/10 36·44 "최소 2초"), 정지 0.4~1.0초, 흰 번쩍 0.15~0.4초.
      카드·정지·번쩍은 req_checks.seg_min_fail(한 장면 2초)에서 빠지고 여기 길이만 따른다(같은 기준 하나).
    - 검은 카드엔 글자(subs)가 있어야 한다. 카드는 편 하나에 2개까지(참고 0~1개).
    - type O 길이 10~40초."""
    segs = [s for s in (e.get('segments') or []) if isinstance(s, dict)]
    kind = lambda s: 'card' if s.get('card') else 'still' if s.get('still') else 'freeze' if s.get('freeze') and not spot_seg(s) else None   # 포맷 R 정지+스포트(1.2초)는 spot_fail이 본다
    brk = [s for s in segs if kind(s) or s.get('flash')]
    is_o = str(e.get('type', '')).upper() == 'O' or any(kind(s) for s in segs)
    if not is_o: return None
    if not brk and not e.get('no_break'): return '포맷 O인데 화면 끊기(card·still·freeze·flash) 없음 — 한 방 순간에 검은 카드·사진·흰 번쩍을 넣거나, 끊기 없는 편이면 no_break에 이유'
    for s in brk:
        sp = (s.get('src') or [0, 0]); spd = s.get('speed', 1.0)
        try: L = (float(sp[1]) - float(sp[0])) / spd
        except Exception: return f'끊기 구간 src를 못 읽음: {sp}'
        k = kind(s)
        if k:
            lo, hi = BREAK_LEN[k]
            if not lo <= L <= hi: return f'{k} {L:.2f}초 — {lo}~{hi}초로(참고 실측)'
            if k == 'card' and not s.get('subs'): return '검은 카드에 글자 없음 — 한 방 대사를 흰 굵은 글씨 2~3줄로(style card)'
        if s.get('flash'):
            f = float(s['flash'])
            if not FLASH_LEN[0] <= f <= FLASH_LEN[1]: return f'흰 번쩍 {f:.2f}초 — {FLASH_LEN[0]}~{FLASH_LEN[1]}초로'
    if sum(1 for s in segs if s.get('card')) > 2: return '검은 카드 3개 이상 — 한 편에 1~2개(한 방 순간만)'
    if str(e.get('type', '')).upper() == 'O' and segs:
        try: tot = sum((float(s['src'][1]) - float(s['src'][0])) / s.get('speed', 1.0) for s in segs)
        except Exception: tot = None
        if tot is not None and not O_DUR[0] <= tot <= O_DUR[1]: return f'포맷 O 길이 {tot:.1f}초 — {O_DUR[0]}~{O_DUR[1]}초로'


# ===== 12/11 포맷 R 정지+스포트 소개(똥꾸뇨옹 6편: wOmZqc2mHXM 27만·bcXq2yyPJik 2,168만·Yvb0lYagd-c 1,549만·y-OcI3PMGo8 1,466만·qbnDzxcU63Y 1,436만·i2NezufKT7A 1,217만,
# 쇼츠 레포 docs/ref-ddongkkunyong/분석.md '같은 포맷 6편') =====
SPOT_FREEZE = (1.0, 1.5)   # 6편 정지 1.20~1.23초(36~37프레임), i2NezufKT7A만 0.93초(28프레임)
SPOT_START = (0.8, 2.5)    # 정지 시작 1.23~1.67초, 첫 컷 안
SPOT_R = (150, 360)        # 딤 원 반지름(1080 기준): 5편 같은 넓이 원 178~294, 똥꾸뇨옹 타원 가로 270·세로 320
SPOT_DIM = (0.33, 0.47)    # 정지 중 원 바깥 밝기 / 직전 프레임: 5편 0.40~0.41
SPOT_LABEL_GAP = (80, 180) # 분홍 소개 상자 가운데 y - 원 아래 끝: 참고 bcXq2yyPJik 126(▲ 52 + 틈 37 + 상자 반 35)
R_DUR = (17, 30)           # 6편 19.3~25.6초
def spot_seg(s):
    return isinstance(s, dict) and any(isinstance(m, (list, tuple)) and len(m) > 5 and m[2] == 'spot' for m in s.get('marks') or [])


def is_r(e):
    segs = [s for s in (e.get('segments') or []) if isinstance(s, dict)]
    return str(e.get('type', '')).upper() == 'R' or any(spot_seg(s) and s.get('freeze') for s in segs)


ANIM_WAVE = dict(amp=(7, 13), wavelength=(150, 200), hz=(8, 16), dur=(0.5, 2.5))  # 12/11 참고 짭쌀떡 11.75~15.85초 대사 상자 3개 실측(폭 10.0px·파장 176px·초당 10·10·15번, 1.23·0.75·2.08초)
WAVE_STYLES = ('blackline', 'line', 'dbox', 'redbox', 'hit', 'sound', 'situ', 'think', 'note', 'spotlabel')
ANIM_SWAY = dict(amp=(3, 10), period=(1.2, 2.2), bob=(0, 30), dur=(0.8, 3.0))  # 12/11 참고 짭쌀떡 GJI0WFQ1Epw 생각 글씨 실측(기울기 0→-8.8°→+2.9°, 한 번 오가는 데 약 1.6초, 위아래 ±20px, 1.53초 보임)


def anim_fail(e):
    """자막 anim(12/11 '물결처럼 파동치는 효과도 다 봐라'): 참고 짭쌀떡 GJI0WFQ1Epw를 60fps 프레임마다 잰 두 가지만 쓴다.
    sway: 생각 글씨(thought) 덩어리째 기울며 흔들림(6.23~7.77초).
    wave: 대사 상자(검은 상자+글씨)가 통째로 세로 물결(11.75~15.85초 상자 3개, 폭 ±10px·파장 176px·초당 10~15번, 0.75~2.08초).
    그 밖의 값(pop 섞인 bounce 등)·범위 밖 값·상자 없는 글씨의 wave는 실패."""
    subs = [s for s in e.get('subs', []) if isinstance(s, (list, tuple))] + [s for g in e.get('segments', []) for s in g.get('subs', [])]
    for s in subs:
        st = s[3] if len(s) > 3 and isinstance(s[3], dict) else {}
        an = st.get('anim')
        if not an:
            continue
        if an == 'wave':
            if st.get('style') not in WAVE_STYLES:
                return f"wave는 상자 있는 대사 자막({'·'.join(WAVE_STYLES)})에만(참고 짭쌀떡은 검은 상자째 출렁임): {s[2]!r}"
            for k, (lo, hi) in ANIM_WAVE.items():
                v = (s[1] - s[0]) if k == 'dur' else st.get(k, dict(amp=10, wavelength=176, hz=10)[k])
                if not lo <= v <= hi:
                    return f"wave {k} {v} 범위 밖({lo}~{hi}, 참고 짭쌀떡 실측): {s[2]!r}"
            continue
        if an != 'sway':
            return f"자막 anim '{an}' 없음(만든 건 sway·wave뿐, 참고 짭쌀떡 실측): {s[2]!r}"
        if st.get('style') != 'thought':
            return f"sway는 생각 글씨(style thought)에만(참고 대사 상자는 sway 없음): {s[2]!r}"
        for k, (lo, hi) in ANIM_SWAY.items():
            v = (s[1] - s[0]) if k == 'dur' else st.get(k, dict(amp=6, period=1.6, bob=12)[k])
            if not lo <= v <= hi:
                return f"sway {k} {v} 범위 밖({lo}~{hi}, 참고 짭쌀떡 실측): {s[2]!r}"
    return None


def spot_fail(e):
    """포맷 R(정지+스포트 소개): 첫 컷 1.2~1.7초에 화면을 1.2초 멈추고, 주인공 동물만 둥글게 남기고 바깥을 0.41배로 어둡게, 원 아래 분홍 ▲ + 분홍 소개 상자, 그동안 배경음악을 끈다.
    참고 6편이 숫자까지 같다(정지 36프레임·딤 0.40~0.41·음악 14~25dB 떨어짐). 편에 한 번만."""
    if not is_r(e): return None
    segs = [s for s in (e.get('segments') or []) if isinstance(s, dict)]
    sp = [i for i, s in enumerate(segs) if spot_seg(s)]
    why = '(포맷 R 참고 똥꾸뇨옹 6편, docs/ref-ddongkkunyong/분석.md)'
    if not sp: return '포맷 R인데 정지+스포트 구간 없음 — 첫 컷 1.2~1.7초에 freeze + marks spot' + why
    if len(sp) > 1: return f'정지+스포트 {len(sp)}번 — 편에 한 번(주인공 소개)만' + why
    i = sp[0]; s = segs[i]
    if not s.get('freeze'): return 'spot 딤 구간이 freeze가 아님 — 화면을 멈추고 딤' + why
    try:
        L = (float(s['src'][1]) - float(s['src'][0])) / s.get('speed', 1.0)
        t0 = sum((float(x['src'][1]) - float(x['src'][0])) / x.get('speed', 1.0) for x in segs[:i])
    except Exception: return f'정지 구간 src를 못 읽음: {s.get("src")}'
    if not SPOT_FREEZE[0] <= L <= SPOT_FREEZE[1]: return f'정지+스포트 {L:.2f}초 — {SPOT_FREEZE[0]}~{SPOT_FREEZE[1]}초로(참고 1.20~1.23초)' + why
    if not SPOT_START[0] <= t0 <= SPOT_START[1]: return f'정지+스포트가 {t0:.2f}초에 시작 — {SPOT_START[0]}~{SPOT_START[1]}초(첫 컷 안, 참고 1.23~1.67초)' + why
    if i and abs(float(segs[i - 1]['src'][1]) - float(s['src'][0])) > 0.1: return '정지 직전 구간이 정지 프레임으로 이어지지 않음 — 달리던 장면이 그대로 멈춰야 한다(앞 구간 src 끝 = 정지 src 시작)' + why
    if not s.get('bgm_mute'): return '정지 동안 배경음악을 안 끔 — bgm_mute: true(참고 6편 음악 -15~-24 → -35~-48dB)' + why
    m = next(m for m in s['marks'] if len(m) > 5 and m[2] == 'spot')
    r, ry = float(m[5]), float(m[6]) if len(m) > 6 and m[6] else float(m[5])
    if not (SPOT_R[0] <= r <= SPOT_R[1] and SPOT_R[0] <= ry <= SPOT_R[1]): return f'딤 원 반지름 {r:.0f}x{ry:.0f} — {SPOT_R[0]}~{SPOT_R[1]}px(주인공 하나만 감싼다)' + why
    if not (len(m) > 7 and m[7]): return '딤 원 아래 분홍 ▲ 없음 — marks spot 8번째 값 true' + why
    lab = [x for x in s.get('subs') or [] if isinstance(x, (list, tuple)) and len(x) > 3 and isinstance(x[3], dict) and x[3].get('style') == 'spotlabel']
    if not lab: return '분홍 소개 상자 없음 — 정지 구간 자막 style spotlabel "*배고픈 늑대*"' + why
    y = lab[0][3].get('y')
    if y is not None and not SPOT_LABEL_GAP[0] <= float(y) - (float(m[4]) + ry) <= SPOT_LABEL_GAP[1]:
        return f'분홍 소개 상자가 원 아래 끝에서 {float(y) - float(m[4]) - ry:.0f}px — {SPOT_LABEL_GAP[0]}~{SPOT_LABEL_GAP[1]}px(y를 빼면 자동 126)' + why
    if e.get('auto_bgm_off') and not e.get('bgm'): return '포맷 R인데 배경음악 없음 — 참고 6편 모두 음악이 깔리고 정지 때만 끊긴다' + why
    if str(e.get('type', '')).upper() == 'R':
        tot = sum((float(x['src'][1]) - float(x['src'][0])) / x.get('speed', 1.0) for x in segs)
        if not R_DUR[0] <= tot <= R_DUR[1]: return f'포맷 R 길이 {tot:.1f}초 — {R_DUR[0]}~{R_DUR[1]}초(참고 19.3~25.6초)' + why


def spot_dim_fail(v, e):
    """렌더 결과에서 정지 가운데 프레임의 원 바깥 밝기를 정지 직전 프레임과 견준다(참고 5편 0.40~0.41배). cues.json bgm_mute_spans로 정지 자리를 찾는다."""
    if not e or not is_r(e): return None
    try: c = json.load(open(os.path.splitext(v)[0] + '.cues.json'))
    except Exception: return '포맷 R인데 cues.json 없음 — 정지 자리를 못 찾음'
    spans = c.get('bgm_mute_spans') or []
    if not spans: return '포맷 R인데 cues.json bgm_mute_spans 없음 — 정지 동안 음악 끄기가 안 들어감'
    a, b = spans[0][:2]
    s = next(s for s in e['segments'] if isinstance(s, dict) and spot_seg(s))
    m = next(m for m in s['marks'] if len(m) > 5 and m[2] == 'spot')
    x, y, r = float(m[3]), float(m[4]), float(m[5]); ry = float(m[6]) if len(m) > 6 and m[6] else r
    import numpy as np
    def fr(t):
        o = run_b('ffmpeg', '-v', 'error', '-i', v, '-ss', f'{t:.3f}', '-frames:v', '1', '-vf', 'scale=1080:1920,format=gray', '-f', 'rawvideo', '-')
        return np.frombuffer(o, np.uint8).reshape(1920, 1080).astype(float)
    pre, mid = fr(max(0, a - 0.07)), fr((a + b) / 2)
    yy, xx = np.mgrid[0:1920, 0:1080]
    out = (((xx - x) / (r + 90)) ** 2 + ((yy - y) / (ry + 90)) ** 2 > 1) & (yy > 480) & (yy < 1550) & (pre > 30)
    if out.sum() < 5000: return None
    k = float(np.median((mid[out] + 2) / (pre[out] + 2)))
    if not SPOT_DIM[0] <= k <= SPOT_DIM[1]: return f'정지 중 원 바깥 밝기 {k:.2f}배 — {SPOT_DIM[0]}~{SPOT_DIM[1]}배(참고 0.40~0.41)'


DCLIP_PAL = ('white', 'green', 'pink', 'gold', 'red', 'cyan', 'yellow')
DCLIP_LEN = (10, 26)          # 참고 호떡구조대 3편 11~22초, 끝은 목소리 멎는 곳까지 여유 1초(예시 25.4초), 같은 포맷 다른 채널 18~19초(xYt 45초는 내레이션 섞은 예외)
DCLIP_UNDER = (7, 11)         # 배경음악이 대사보다 7.3~10.5dB 아래(3편 실측)
DCLIP_GAP = (0.6, 3.0)        # 마지막 한 방 직전 음악 끊김 0.8~2.8초(enxc 10.2~12.2·13.7~14.9, fYy8 17.2~20.0, Op0 7.7~8.7)


def dubclip_fail(e):
    """포맷 S(옛날 더빙 애니 한 장면 + 낱말 쌓기, 참고 호떡구조대 enxcdZlpbhY 227만·채널 중간값의 약 191배, docs/ref-hotteok/분석.md).
    제목 2줄, 낱말은 말한 순간 짧게(9자 이하) 쌓고 문장 끝에 지운다, 실사 사진·검은 칸 끼우기, 음악은 대사보다 7~11dB 아래 + 한 방 직전 끊김, 효과음 거의 없음."""
    if e.get('layout') != 'dubclip': return None
    why = '(포맷 S 참고 호떡구조대 3편, docs/ref-hotteok/분석.md)'
    t = e.get('title') or []
    if not (isinstance(t, list) and len(t) == 2): return '제목이 두 줄(흰 줄·노랑 줄)이 아님' + why
    if any(len(str(x).replace(' ', '')) > 12 for x in t): return f'제목 한 줄이 12자 넘음: {t}' + why
    try: L = float(e['src'][1]) - float(e['src'][0])
    except Exception: return f'src [시작, 끝]을 못 읽음: {e.get("src")}'
    if not DCLIP_LEN[0] <= L <= DCLIP_LEN[1]: return f'길이 {L:.1f}초 — {DCLIP_LEN[0]}~{DCLIP_LEN[1]}초(참고 11~22초)' + why
    w = sorted([x for x in e.get('words') or [] if isinstance(x, dict)], key=lambda x: x.get('t', 0))
    if len(w) < 6: return f'낱말 자막 {len(w)}개 — 말한 낱말을 말한 순간마다 띄운다(참고 19초에 37개)' + why
    for x in w:
        if len(str(x.get('text', '')).replace(' ', '')) > 9: return f"낱말 자막 '{x.get('text')}'가 9자 넘음 — 낱말·짧은 말 덩이로 나눈다" + why
        c = x.get('color', 'white')
        if isinstance(c, str) and c not in DCLIP_PAL: return f"낱말 색 '{c}'는 팔레트 밖({'·'.join(DCLIP_PAL)})" + why
        if not (68 <= float(x.get('x', 0)) <= 1012 and 428 <= float(x.get('y', 0)) <= 1552): return f"낱말 '{x.get('text')}' 자리({x.get('x')},{x.get('y')})가 칸(68~1012, 428~1552) 밖" + why
    cl = sorted(float(c) for c in e.get('clears') or [])
    if not cl: return '낱말을 지우는 때(clears) 없음 — 문장 끝마다 한꺼번에 지운다' + why
    edges = [-1.0] + cl + [1e9]
    for a, b in zip(edges, edges[1:]):
        n = sum(1 for x in w if a <= float(x['t']) < b)
        if n > 5: return f'{a:.1f}~{b:.1f}초에 낱말 {n}개가 쌓임 — 한 번에 5개까지(참고 최대 4~5개)' + why
    if not e.get('inserts'): return '끼워 넣기(실사 사진·검은 칸) 없음 — 엉뚱한 말에 진짜 사진으로 답한다(참고 오징어·등대 사진)' + why
    for it in e['inserts']:
        if it.get('kind') not in ('photo', 'black', 'clip'): return f"끼워 넣기 kind '{it.get('kind')}'(photo·black·clip만)"
        if not 0.5 <= float(it['end']) - float(it['at']) <= 4.5: return f"끼워 넣기 {float(it['end']) - float(it['at']):.1f}초 — 0.5~4.5초(참고 1.8~4초)" + why
    if not e.get('bgm'): return '배경음악 없음 — 참고 3편 모두 0초부터 깐다' + why
    u = float(e.get('bgm_under_db', 8))
    if not DCLIP_UNDER[0] <= u <= DCLIP_UNDER[1]: return f'bgm_under_db {u} — {DCLIP_UNDER[0]}~{DCLIP_UNDER[1]}dB(참고 7.3~10.5)' + why
    cuts = [c for c in e.get('bgm_cuts') or [] if DCLIP_GAP[0] <= float(c[1]) - float(c[0]) <= DCLIP_GAP[1]]
    if not cuts: return f'한 방 직전 음악 끊김(bgm_cuts {DCLIP_GAP[0]}~{DCLIP_GAP[1]}초) 없음' + why
    if not any(float(c[1]) <= float(w[-1]['t']) + 0.3 for c in cuts): return '음악 끊김이 마지막 낱말(한 방) 뒤에 있음 — 한 방 직전에 끊고 한 방과 함께 다시 넣는다' + why
    if len(e.get('sfx') or []) > 1: return f"효과음 {len(e['sfx'])}개 — 참고 3편 덧붙인 효과음 0개, 1개까지" + why


PREVIEW_WORD = re.compile(r'preview|teaser|미리보기|예고|プレビュー|予告', re.I)


def rank_ep(e):
    """순위 편: 편 JSON rank 키, 구간 rank, type A, 제목 TOP N."""
    segs = [s for s in (e.get('segments') or e.get('segs') or []) if isinstance(s, dict)]
    t = json.dumps(e.get('title'), ensure_ascii=False)
    return bool(e.get('rank') or any('rank' in s for s in segs) or str(e.get('type', '')).startswith('A') or re.search(r'TOP ?\d', t, re.I)), segs


def rank_preview_fail(e):
    """12/09 사용자 "첫 2초 보여주고 이런개근본없는포맷은어디서자꾸말하는거임 ?? 그냥 바로 54321 보여줘".
    순위 편은 첫 구간이 가장 낮은 순위(5위)다. 그 앞에 미리보기·예고가 있으면 막는다.
    숨긴 미리보기도 막는다: 순위 없는 첫 구간, 미리보기 옵션(rank_preview_list·lv_preview_rank), fun.moments의 preview·미리보기,
    5위 이름표를 단 첫 구간이 다른 순위 장면(같은 원본 같은 초)을 미리 쓴 것(kp-en-2x-dance·iu20·bts-games·horror 12/09)."""
    isr, segs = rank_ep(e)
    if not isr: return None
    why = ' — 순위 편은 미리보기 없이 가장 낮은 순위부터 바로 시작한다(사용자 12/09 "그냥 바로 54321")'
    for k in ('rank_preview_list', 'lv_preview_rank', 'preview', 'teaser'):
        if e.get(k): return f'순위 편에 미리보기 옵션 {k}' + why
    for m in (e.get('fun') or {}).get('moments') or []:
        if isinstance(m, (list, tuple)) and any(PREVIEW_WORD.search(str(x)) for x in m[1:]): return f'순위 편 fun.moments에 미리보기 장면 {m[0]}초 "{str(m[1])[:40]}"' + why
    if not segs: return None
    if any(PREVIEW_WORD.search(k) and s.get(k) for s in segs for k in s): return '순위 편 구간에 미리보기 표시' + why
    rs = [s.get('rank') for s in segs]
    if rs[0] is None: return '순위 편 맨 앞 구간에 순위가 없음(미리보기 구간)' + why
    if any(r is None for r in rs): return f'순위 편 {rs.index(None)}번 구간에 순위가 없음' + why
    try: rs = [int(r) for r in rs]
    except Exception: return f'구간 rank가 숫자가 아님: {rs[:6]}'
    labels = (e.get('rank') or {}).get('labels') if isinstance(e.get('rank'), dict) else None
    n = len(labels) if labels else max(rs)
    if rs[0] != n: return f'순위 편 첫 구간이 {rs[0]}위(가장 낮은 {n}위가 아님)' + why
    if any(b > a for a, b in zip(rs, rs[1:])): return f'순위가 {n}→1로 내려가지 않음: {rs}' + why
    top = e.get('source')
    key = lambda s: s.get('source') or s.get('src_file') or top
    for i, s in enumerate(segs):
        if rs[i] != n: break
        a, b = (list(s.get('src') or []) + [None, None])[:2]
        if a is None or b is None: continue
        for j, o in enumerate(segs):
            if rs[j] == n or key(o) != key(s): continue
            oa, ob = (list(o.get('src') or []) + [None, None])[:2]
            if oa is None or ob is None: continue
            if min(b, ob) - max(a, oa) > 0.3: return f'{n}위 {i}번 구간이 {rs[j]}위 장면(원본 {oa}~{ob}초)을 미리 씀 = 미리보기' + why


def rank_list_fail(e, c):
    """12/09 사용자 "순위가 다 안 끝났는데 순위 텍스트가 없어지는 애들이 있다".
    순위 목록은 첫 순위 시작부터 1위 끝까지 한 번도 안 사라진다. 렌더 기록(cues.json)의 rank_list_spans로 빈틈을 잰다.
    rank_hide(목록 접기) 구간이 있거나, 첫 순위가 0초에 시작하지 않으면(앞에 미리보기) 막는다. c = cues.json 내용(make_short.py 편만)."""
    isr, segs = rank_ep(e)
    if not isr: return None
    why = ' — 순위 목록은 첫 순위부터 1위 끝까지 한 번도 안 사라진다(사용자 12/09). 얼굴을 가리면 rank_x·rank_y로 자리만 옮긴다'
    hid = [i for i, s in enumerate(segs) if s.get('rank_hide')]
    if hid: return f'rank_hide로 목록을 접는 구간 {hid}' + why
    if c is None or not c.get('rank_labels'): return None   # 목록을 그리지 않는 렌더(목록 없는 순위 편)는 rank_preview_fail이 순서만 본다
    if 'rank_list_spans' not in c or c.get('rank_end') is None: return '렌더 기록에 순위 목록 구간(rank_list_spans) 없음 — 지금 make_short.py로 다시 렌더한다'
    st = (c.get('rank_starts') or [None])[0]
    if st is None: return '렌더 기록에 순위 시작(rank_starts) 없음'
    if st > 0.1: return f'첫 순위가 {st:.2f}초에 시작(앞에 순위 없는 구간 = 미리보기) — 0초부터 가장 낮은 순위로 바로 시작한다(사용자 12/09 "그냥 바로 54321")'
    end, t, gaps = float(c['rank_end']), 0.0, []
    for a, b in sorted((float(a), float(b)) for a, b in c['rank_list_spans']):
        if a - t > 0.05: gaps.append((t, a))
        t = max(t, b)
    if end - t > 0.05: gaps.append((t, end))
    if gaps: return '순위 목록이 안 보이는 시간: ' + ', '.join(f'{a:.2f}~{b:.2f}초' for a, b in gaps[:4]) + f' (1위 끝 {end:.2f}초)' + why


def black_fail(v, ep=None):
    """vb15 결혼식(사용자 12/06): 클립 전환 사이에 검은 화면이 나감. ffmpeg blackdetect d=0.1로 본편 안 검은 구간을 잡는다.
    순위 포맷의 검은 전환(transition.type black·end_card, our-format 포맷 A: 참고 4편)과 영상 맨 앞·맨 끝 페이드는 뺀다."""
    if ep and ((ep.get('transition') or {}).get('type') == 'black' or ep.get('end_card')): return None
    cards = []   # 12/09 포맷 O 검은 글자 카드는 일부러 넣은 검은 화면이다(cues.json card_spans 또는 구간 card)
    if ep and any(isinstance(s, dict) and s.get('card') for s in ep.get('segments') or []):
        try: cards = json.load(open(os.path.splitext(v)[0] + '.cues.json')).get('card_spans') or []
        except Exception: return None
    r = run('ffmpeg', '-nostats', '-i', v, '-vf', 'blackdetect=d=0.1:pic_th=0.98', '-an', '-f', 'null', '-')
    d = dur(v)
    bad = [(float(a), float(b)) for a, b in re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', r.stderr) if float(a) > .05 and float(b) < d - .05]
    bad = [(a, b) for a, b in bad if not any(ca - .1 <= a and b <= cb + .1 for ca, cb in cards)]
    if bad: return '본편에 검은 화면: ' + ', '.join(f'{a:.1f}~{b:.1f}초' for a, b in bad[:4])


def _rms(v):
    b = run_b('ffmpeg', '-v', 'error', '-i', v, '-vn', '-ac', '1', '-ar', '8000', '-f', 's16le', '-')
    x = np.frombuffer(b, np.int16).astype(float)
    return x


def run_b(*c): return subprocess.run(c, capture_output=True).stdout


def tail_cut_fail(x, sr=8000, ratio=.7):
    """karina-santa(사용자 12/05): 곡이 한창인데 영상이 끊김. 마지막 1초 소리 크기가 영상 전체 중간값의 70% 이상이면 곡 중간 끊김으로 본다."""
    w = sr // 4; n = len(x) // w
    if n < 8: return None
    e = np.sqrt((x[:n * w].reshape(n, w) ** 2).mean(1)); med = np.median(e)
    if med < 50: return None   # 거의 무음
    tail = np.sqrt((x[-sr:] ** 2).mean())
    if tail >= ratio * med: return f'마지막 1초 소리가 중간값의 {tail / med:.0%}(70% 이상) — 곡 중간에서 끊김. 곡 끝이나 소리가 내려가는 곳까지 늘린다'


def tail_fail(v, mix=None):
    """원본 노래를 살린 편(mix.json: 배경음악 끔+원본 음악 50% 이상, 또는 음악만)에만 건다."""
    try: m = json.load(open(mix or v + '.mix.json'))
    except Exception: return None
    if not ((m.get('bgm_off') and m.get('source_music_ratio', 0) >= .5) or m.get('music_only')): return None
    return tail_cut_fail(_rms(v))


def sub_lines(e):
    n = len([x for x in e.get('subs') or [] if x]) + len([x for x in e.get('narr') or [] if x])
    for s in e.get('segments') or []: n += len(s.get('subs') or []) + len(s.get('narr') or [])
    for s in e.get('segs') or []:
        if isinstance(s, dict): n += len(s.get('subs') or []) + len(s.get('narr') or [])
    return n


def answer_label_fail(e):
    """12/08 사용자 "정답: 이건 도대체 왜 붙이는 거임?". 스킬의 fun.answer는 '마지막 컷이 제목이 약속한 결말'이라는 내부 기록이다.
    화면 자막에 '정답:'·'Answer:'·'答え:' 같은 머리말을 붙여 찍지 않는다. fun·source_urls 같은 기록 칸은 보지 않는다."""
    skip = {'fun', 'source_urls', 'must_show', 'evidence', 'why', 'note', 'notes', 'moments', 'arc', 'variation'}
    pat = re.compile(r'^\s*[\(\[]?\s*(정답|answer|答え|正解|정답은)\s*[:：]', re.I)
    hits = []
    def walk(x, k=None):
        if k in skip: return
        if isinstance(x, dict):
            for kk, v in x.items(): walk(v, kk)
        elif isinstance(x, list):
            for v in x: walk(v, k)
        elif isinstance(x, str) and pat.search(x): hits.append(x)
    walk(e)
    return f'화면 자막에 "정답:" 머리말 — {hits[0][:40]} (결말 장면은 대사·상황 자막으로만, 사용자 12/08)' if hits else None


def credit_overlap_hits(res, credit):
    """OCR 결과 [[글,신뢰도,x,y,w,h],..](y는 아래 기준)에서 출처 줄 상자가 다른 글자 상자와 겹치는지. 겹친 글자 목록."""
    key = [w for w in re.split(r'[\s:：]+', str(credit)) if len(w) >= 4][:2] + ['원본:', 'Source:', '元動画']
    cr = [r for r in res if any(k.lower()[:6] in r[0].lower() for k in key)]
    out = []
    for c in cr:
        _, _, cx, cy, cw, chh = c
        for r in res:
            if r is c or r in cr: continue
            _, _, x, y, w, h = r
            if x < cx + cw and cx < x + w and y < cy + chh and cy < y + h: out.append(r[0])
    return out


def credit_overlap_fail(v, ep=None):
    """12/08 사용자 "겹치자나": 출처 줄이 제목 둘째 줄 아래에 붙어 글자가 겹쳤다. 1초·영상 중간 프레임을 OCR해 출처 줄 상자가 다른 글자와 겹치면 실패."""
    c = str((ep or {}).get('credit') or '')
    if not c: return None
    hits = []
    with tempfile.TemporaryDirectory() as d:
        for t in (1.0, max(dur(v) / 2, 1.0)):
            f = f'{d}/c{t:.1f}.png'
            run('ffmpeg', '-v', 'error', '-y', '-ss', f'{t}', '-i', v, '-frames:v', '1', f)
            if not os.path.exists(f): continue
            o = fastvision.run('ocr_ko.py', [f])
            if o.returncode: return 'OCR 실행 실패(출처 줄 겹침 검사): ' + o.stderr[-80:]
            hits += [f'{t:.0f}초 "{h[:16]}"' for h in credit_overlap_hits(json.loads(o.stdout)[f], c)]
    if hits: return '출처 줄이 다른 글자와 겹침: ' + ', '.join(hits[:3]) + ' — 제목 아래 끝과 영상 칸 사이 빈자리에 두거나 제목을 올린다(사용자 12/08)'


def credit_fail(e):
    """12/08 사용자 "각 채널 영상만들때 출처 정확히적어 그 영상밑에든 어디드 설명에도적고". 남의 영상으로 만든 편은
    화면 출처 줄(credit)에 원본 채널 이름을 적는다. 비우면(12/07 블라인드 감점 때문에 끈 방식) 막는다. 설명란 출처는 my-sns sns_queue.py가 막는다."""
    c = str(e.get('credit') or '').strip()
    if not c: return '화면 출처 줄 없음 — credit에 "원본: <채널 이름> <프로그램/영상 이름>"(영어 Source:, 일본어 元動画:)을 적는다(사용자 12/08)'
    if len(c) < 4: return f'화면 출처 줄이 너무 짧음({c}) — 원본 채널 이름을 정확히'
    return None


def no_subs_fail(e, lang):
    """nm13(사용자 12/06 02:55): 외국어 대사 원본인데 한국어 자막이 0줄. 자막 0줄이면 원본 말 언어를 src_speech_lang(ko·en·ja·none)에 적게 하고,
    채널 언어와 다르면 원본에 박힌 채널 언어 자막을 살린다고(burned_subs: true) 적어야 통과."""
    if e.get('rank') or sub_lines(e): return None
    sl = e.get('src_speech_lang')
    if not sl: return '자막이 0줄인데 원본 말 언어(src_speech_lang: ko·en·ja·none) 안 적음'
    if sl in ('none', lang) or e.get('burned_subs') is True: return None
    return f'원본 대사가 {sl}인데 {lang} 자막이 0줄 — 자막을 달거나 원본에 박힌 자막을 살린다면 burned_subs: true'


def ref_bgm_fail(e):
    """cm1·cm2(사용자 12/06 "bgm이랑 효과음이다르잖아"): 참고 쇼츠가 있는 편이 배경음악을 깔면 참고가 쓴 곡 이름을 먼저 찾아 적고(ref_bgm.title, 찾은 방법 found_by),
    bgm_credit에 그 곡 이름이 들어 있어야 한다. 곡을 못 찾았으면 ref_bgm.unknown에 시도한 방법. 비슷한 무료곡으로 대체하지 않는다."""
    if not (isinstance(e.get('source_urls'), dict) and e['source_urls'].get('reference')) or not e.get('bgm'): return None
    _b = e['bgm'].get('file') if isinstance(e['bgm'], dict) else e['bgm']
    if e.get('bgm_user_pick') and e['bgm_user_pick'] == os.path.basename(str(_b)): return None   # 12/10 사용자가 사이트에서 직접 고른 곡은 참고 곡 대신 써도 된다(bgm_user_pick = 지금 곡 파일일 때만)
    r = e.get('ref_bgm') or {}
    if r.get('title'):
        if len(str(r.get('found_by', ''))) < 4: return 'ref_bgm.found_by(곡 이름을 찾은 방법) 없음'
        if r['title'].lower() not in str(e.get('bgm_credit', '')).lower():
            # 12/10 Buttercup Content ID 전 세계 차단: 참고 곡이 bgm.json에 라이선스 없는 곡으로 적혀 있으면 원곡을 못 깐다(bgm_fail).
            # 그때만 라이선스 곡으로 바꾼 이유(ref_bgm.swap_why)를 적으면 대체를 허용한다. 라이선스 있는 참고 곡은 여전히 원곡만.
            pool = json.load(open(f'{REPO}/episodes/assets/bgm.json'))
            def same_song(v):   # 참고 곡 이름과 bgm.json 표기(작가 'Song' …)가 같은 곡인지: 따옴표 안 곡 이름이 ref_bgm.title에 있거나 title이 표기 안에 있으면 같다
                c = str(v.get('credit', '')).lower(); t = r['title'].lower()
                return t in c or any(n.strip() and n.strip() in t for n in re.findall(r"'([^']+)'", c))
            ref_unlicensed = any(isinstance(v, dict) and same_song(v) and v.get('license') not in BGM_LICENSES for v in pool.values())
            if ref_unlicensed and len(str(r.get('swap_why', ''))) >= 8: return None
            return f'참고가 쓴 곡 "{r["title"]}"이 아닌 곡을 깖(bgm_credit={e.get("bgm_credit")}) — 비슷한 무료곡 대체 금지'
        return None
    if len(str(r.get('unknown', ''))) >= 8: return None
    return '참고 쇼츠의 배경음악 곡 이름(ref_bgm.title)을 찾아 적는다. 못 찾았으면 ref_bgm.unknown에 시도한 방법'


MARK = re.compile(r'@[\w.]{3,}|tiktok|douyin|抖音|kuaishou|capcut|instagram', re.I)
def watermark_hits(res, ours=()):
    """OCR 결과 [[글,신뢰도,x,y,w,h],..] 중 남의 계정·로고 글자. 우리가 화면에 쓴 글(ours)은 뺀다."""
    mine = ' '.join(ours).lower()
    # 12/09 jp21 고양이 편: ko-KR OCR이 우리 출처 줄 "元動画: @animal_family015 (TikTok)"의 한자 머리를 "ㅠE:"로 잘못 읽어 남의 계정으로 잡음.
    # 첫 @계정·로고 낱말부터 끝까지(6자 이상)가 우리가 쓴 글 안에 그대로 있으면 우리 글로 본다(한 줄짜리 "@계정"·"TikTok"은 원래도 우리 글이면 통과였다).
    asc = lambda t: t[MARK.search(t).start():].lower().strip()   # 첫 @계정·로고 낱말부터 끝까지(오독된 머리는 버림)
    return [t for t, c, x, y, w, h in res if MARK.search(t) and t.lower().strip() not in mine and not (len(asc(t)) >= 6 and asc(t) in mine)]


def watermark_fail(v, ep=None):
    """karina-santa(사용자 12/05): 팬 직캠 워터마크가 보임. 첫 프레임(0.3초)만 OCR로 본다(가능한 범위. 영상 중간·그림 로고는 장면판 눈 확인)."""
    with tempfile.TemporaryDirectory() as d:
        run('ffmpeg', '-v', 'error', '-y', '-ss', '0.3', '-i', v, '-frames:v', '1', d + '/f.png')
        if not os.path.exists(d + '/f.png'): return None
        o = fastvision.run('ocr_ko.py', [d + '/f.png'])
        if o.returncode:   # OCR을 못 돌리면 통과시키지 않고 눈으로 본 기록을 요구한다(12/07 검수 8)
            try: eye = json.load(open(v + '.review.json')).get('watermark_eye', '')
            except Exception: eye = ''
            return None if len(str(eye)) >= 8 else 'OCR 실행 실패(워터마크 검사) — 경고: review.json에 watermark_eye("첫 프레임에 남의 계정·로고 없음" 등 본 내용)를 적는다: ' + o.stderr[-80:]
        res = json.loads(o.stdout)[d + '/f.png']
    h = watermark_hits(res, texts(ep or {}) + [str((ep or {}).get('credit', ''))] + [str(s.get('credit', '')) for s in (ep or {}).get('segments', []) if isinstance(s, dict)] + [str(((ep or {}).get('channel') or {}).get('handle', '')), str(((ep or {}).get('channel') or {}).get('name', ''))])  # 우리 채널 머리글(핸들)은 남의 계정이 아니다
    if h: return '첫 프레임에 남의 계정·로고 글자: ' + ', '.join(h[:3]) + ' — 공식 영상으로 바꾸거나 그 구간을 뺀다'



# ── 12/09 cm-refmorgan 사용자 "자막으로 왜 화면 대부분을 가리지 ??? 자막으로는 최소한으로 가리는 게 규칙 아냐 ??? 스킬 고쳐 검증이랑"
# 원본 영어 문구를 덮으려고 영상 한가운데에 가로 전체 검은 자막 띠(약 250px)와 번역 박스·댓글 카드를 얹어 영상 칸의 약 23%를 가렸다.
BOX_COVER_MAX = .08   # 영상 칸 안 박스(자막 띠·번역 박스·카드) 넓이 평균 상한(실측은 SKILL.md 자막 가림 절)


def _box_rects(g, min_area):
    """한 프레임(회색 uint8)에서 우리가 얹은 박스로 볼 사각형.
    평평한 덩어리(5x5 안 밝기 차 3 이하, 한 색: 표준편차 2 미만) 중 왼쪽·오른쪽 끝이 줄마다 3px 안으로 같은(곧은 세로 변) 줄이 16줄 넘게 이어지고,
    그 위·아래 바로 바깥 줄이 박스 색과 60% 넘게 다르고(또렷한 가로 변), 영상 칸 위·아래 끝에 붙지 않은 것. 안의 글자 구멍은 줄 폭으로 채워 센다.
    자연 배경(흰 스튜디오 벽·검은 옷·흔들린 어둠)은 밝기가 조금씩 변하거나 변이 들쭉날쭉하거나 영상 끝에 붙어 빠진다(12/09 bp-roast 흰 벽·cm-refmorgan 흔들린 어둠 실측)."""
    import cv2
    k = np.ones((5, 5), np.uint8); H = g.shape[0]
    flat = ((cv2.dilate(g, k) - cv2.erode(g, k)) <= 3).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(flat, connectivity=4)
    out = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if area < min_area or w < 40 or h < 16: continue
        c = lab[y:y + h, x:x + w] == i
        val = float(np.median(g[y:y + h, x:x + w][c]))
        if g[y:y + h, x:x + w][c].std() >= 2: continue
        rows = np.where(c.any(1))[0]
        fi = np.array([np.argmax(c[r]) for r in rows]); la = np.array([w - 1 - np.argmax(c[r][::-1]) for r in rows])
        wide = (la - fi) >= .5 * (la - fi).max()
        if not wide.any(): continue
        mf, ml = np.median(fi[wide]), np.median(la[wide])
        core = rows[(np.abs(fi - mf) <= 3) & (np.abs(la - ml) <= 3)]
        if len(core) < 16 or ml - mf < 40: continue
        runs = np.split(core, np.where(np.diff(core) > 1)[0] + 1); r = max(runs, key=len)
        if len(r) < 16: continue
        top, bot = y + int(r[0]), y + int(r[-1]); x0, x1 = x + int(mf), x + int(ml)
        if top <= 8 or bot >= H - 9: continue
        if (np.abs(g[top - 8, x0:x1 + 1].astype(float) - val) > 15).mean() < .6 or (np.abs(g[bot + 8, x0:x1 + 1].astype(float) - val) > 15).mean() < .6: continue   # 덩어리는 5x5 때문에 2px 안쪽에서 잡히니 8px 바깥을 본다
        out.append((x0, top, x1 - x0 + 1, bot - top + 1))
    return out


def box_cover_ratio(a):
    """프레임 배열(n,H,W 회색)에서 영상 칸 안을 덮은 박스(자막 띠·번역 박스·댓글 카드) 넓이 비율(프레임 평균).
    영상 칸 = 가로 85% 넘게 시간에 따라 움직이는 줄(8px 블록 시간 표준편차 > 8)의 첫 줄~끝 줄(영상 위아래 검은 여백·제목 띠·영상 밖 자막 칸은 빠짐, 그 안의 띠는 포함)."""
    a = np.asarray(a)
    if a.ndim != 3 or len(a) < 4: return 0.0
    n, H, W = a.shape; B = 8; h, w = H // B * B, W // B * B
    m = a[:, :h, :w].astype(float).reshape(n, h // B, B, w // B, B).mean((2, 4))
    full = np.where((m.std(0) > 8).mean(1) >= .85)[0]
    if len(full) < 4: return 0.0
    y0, y1 = full[0] * B, (full[-1] + 1) * B; area = (y1 - y0) * W; r = []
    for f in a:
        mask = np.zeros((H, W), bool)
        for x, y, bw, bh in _box_rects(np.ascontiguousarray(f[y0:y1]).astype(np.uint8), area * .004): mask[y0 + y:y0 + y + bh, x:x + bw] = True
        r.append(mask.sum() / area)
    return float(np.mean(r))


def frames_hi(v, n=24):
    def go():
        d = dur(v)
        bs = grab_raw(v, [f'{d * (i + .5) / n:.2f}' for i in range(n)], 'scale=540:960,format=gray', 540 * 960)
        return np.array([np.frombuffer(b, np.uint8).reshape(960, 540) for b in bs if b is not None])
    return _memo(('frames_hi', n), v, go)


def newsmotion_video_idx(ep, total, n=24):
    """12/11 포맷 Q(build_newsmotion): 그래픽 구간은 영상이 없고 흐린 정지 배경 위 기사 캡처 카드가 내용 자체다(사용자 지시 2 "자료 찾아서 보여주고").
    자막이 영상을 가리는지는 영상(video) 구간 프레임에서만 잰다. frames_hi와 같은 시각 d*(i+.5)/n."""
    O = ((ep or {}).get('out') or {}).get('segments') or []; K = (ep or {}).get('segments') or []
    if not O or len(O) != len(K) or not total: return None   # out.segments = 구간마다 [a, b] (완성본 초), 종류는 segments[i].kind
    vids = [o for o, s in zip(O, K) if s.get('kind') == 'video']
    return [i for i in range(n) if any(a <= total * (i + .5) / n < b for a, b in vids)]


def box_cover_fail(v, ep=None, a=None):
    if a is None and (ep or {}).get('renderer') == 'scripts/build_newsmotion.py':
        a = frames_hi(v); idx = newsmotion_video_idx(ep, dur(v), len(a))
        if idx is not None: a = a[idx]
    r = box_cover_ratio(frames_hi(v) if a is None else a)
    if r > BOX_COVER_MAX: return f'자막 박스·띠·카드가 영상 칸의 {r:.0%}를 덮음({BOX_COVER_MAX:.0%} 넘음) — 가로 전체 띠 대신 글자만(흰 글씨+검정 테두리) 쓰고 박스는 글자 크기만큼만(사용자 12/09 "자막으로는 최소한으로 가리는 게 규칙")'


# 유튜브 공식 안전 영역: Google "Universal Video Ad Safe Zones"(services.google.com/fh/files/misc/universalsafezones-youtube.pdf,
# "Approved for use across all screens, formats & campaign types", 세로 1080x1920 예: 위 288·왼쪽 48·오른쪽 192·아래 672px가 UI 자리).
# 일반(광고 아닌) 쇼츠의 픽셀 숫자는 공식 문서에 없다(support.google.com/youtube/answer/16215842는 편집기 안내선만 말함) → 공식 숫자인 아래 672px를 쓴다.
UI_BOTTOM = 672


def _norm(s):
    return re.sub(r'[^0-9a-z가-힣ぁ-んァ-ン一-龥]', '', str(s).lower())


def ui_zone_hits(res, ours, H=1920, crop_y=0, ch=None):
    """OCR 결과(잘라 낸 그림 기준 0~1, 아래가 0)에서 우리 자막 글이 화면 아래 UI_BOTTOM px 안에 들어간 것."""
    ch = ch or H - crop_y; lim = H - UI_BOTTOM; out = []
    ours = [_norm(x) for x in ours if len(_norm(x)) >= 3]
    for t, c, x, y, w, h in res:
        n = _norm(t)
        if len(n) < 3 or c < .3: continue
        bottom = crop_y + (1 - y) * ch                  # 글 상자 아래끝(위에서 잰 px)
        if bottom > lim + 4 and any(n in o or (len(o) >= 3 and o in n) for o in ours): out.append((t, int(bottom)))
    return out


def ui_zone_fail(v, ep=None, step=1.0):
    """12/09 조율 지시: 쇼츠 아래쪽 UI(제목·채널·구독 버튼) 자리에 우리 자막이 들어가면 실패. 1초마다 아래 672px를 OCR해 편 JSON 자막 글과 맞댄다(원본에 박힌 글은 빼려고)."""
    ours = texts(ep or {})
    if not ours: return None
    H = 1920; y0 = H - UI_BOTTOM - 120                   # 경계에 걸친 글도 잡게 조금 위부터
    with tempfile.TemporaryDirectory() as d:
        run('ffmpeg', '-v', 'error', '-nostdin', '-y', '-i', v, '-vf', f'fps={1 / step},crop=1080:{H - y0}:0:{y0}', d + '/u_%04d.png')
        fs = sorted(glob.glob(d + '/u_*.png'))
        if not fs: return None
        o = fastvision.run('ocr_ko.py', fs)
        if o.returncode: return 'OCR 실행 실패(아래 UI 자리 검사): ' + o.stderr[-80:]
        res = json.loads(o.stdout)
    hits = [(round(i * step, 1), h) for i, f in enumerate(fs) for h in ui_zone_hits(res[f], ours, H, y0)[:1]]
    cp = v[:-4] + '.cues.json'  # 12/10 원본 티셔츠 글씨 조각("EMAN"·"Val")이 우리 자막 글 일부와 겹쳐 실패로 잡힘 → 그 시각 우리 자막 상자가 실제로 UI 자리에 닿을 때만 센다
    if hits and os.path.exists(cp):
        subs = json.load(open(cp)).get('subs') or []
        lim = H - UI_BOTTOM
        def ours_low(t):
            return any(s['a'] - 0.5 <= t <= s['b'] + 0.5 and any(b[3] > lim + 4 for b in s.get('boxes') or [[0, 0, 0, s.get('y', 0) + 40]]) for s in subs)
        hits = [h for h in hits if ours_low(h[0])]
    if hits: return f'자막이 쇼츠 아래 UI 자리(아래 {UI_BOTTOM}px, 유튜브 공식 안전 영역)에 들어감: ' + ', '.join(f'{t}초 "{h[0][:14]}"(y {h[1]})' for t, h in hits[:4]) + f' — 자막을 y {H - UI_BOTTOM}px 위로 올린다'


WARN_ONLY = ('글자 상자가 머리 위', '영상에 원본 한글이 보임', 'ko_text_ok여도 한글이')   # 사용자 12/11 "순위목록이 사람머리덮는거누크게상관업ㄱ어 원본 한글자막 남아있는것도 상관없고" → 실패에서 경고로(다른 글자 상자·자막 얼굴 검사는 실패 그대로)
WARNS = []


def check(v, ep=None, mix=None, blind_ref=None):
    f, name = [], os.path.basename(v).rsplit('.', 1)[0]
    WARNS.clear()
    ch = channel(name)
    if not ch: return [f'어느 채널인지 모름({name})']
    ep = ep or f'{REPO}/episodes/{name}.json'
    add = lambda x: (WARNS.append(x) if x.startswith(WARN_ONLY) else f.append(x)) if x else None
    if not os.path.exists(ep): add(f'설정 파일 없음: {ep}')
    else:
        e = json.load(open(ep))
        add(lang_fail(e, ch[1])); add(overlap_fail(e)); add(bgm_fail(e, name)); add(open_fail(e)); add(must_show_fail(e)); add(ref_cover_fail(e)); add(moments_fail(e)); add(arc_fail(e)); add(identity_fail(e)); add(edit_fail(e)); add(fun_fail(e)); add(title_sub_fail(e, ep)); add(cut_fail(e, name)); add(fun_kind_fail(e)); add(fun_order_fail(e, dur(v))); add(rank_preview_fail(e)); add(no_subs_fail(e, ch[1])); add(ref_bgm_fail(e)); add(bgm_vocal_fail(e, dur(v))); add(credit_fail(e)); add(answer_label_fail(e)); add(dub_sync_fail(e)); add(break_fail(e)); add(spot_fail(e)); add(anim_fail(e)); add(dubclip_fail(e))          # "외국인이보는거라며 근데왜 … 한국자막임 ?"
        if not re.search(r'https?://', json.dumps(e)): add('원본 링크 없음')
    s = run('ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', v).stdout.strip().strip(',')
    if s != '1080,1920': add(f'크기 {s}(1080x1920 아님)')
    # 12/10 속도 개선: 아래 검사들은 서로 기다릴 일이 없어 동시에 돌린다(예전엔 한 줄씩 차례로 2~3분, 부하 높을 때 9분).
    # 실패 문구와 순서는 예전과 같다(각 검사가 낸 문구를 원래 순서대로 붙인다).
    E = json.load(open(ep)) if os.path.exists(ep) else None
    def t_picture(): return picture_fail(frames(v))            # "틀자마자 개최악", "가운데정렬"
    def t_layout():
        r = run('python3', f'{D}/layout_check.py', v)           # "가운데보다 좀 더 올리라고"
        return ['세로 배치: ' + '; '.join(l.strip() for l in r.stdout.splitlines() if 'FAIL 가' in l)[:160]] if r.returncode else []
    def t_sound():
        import mix_check, level_out
        o = [mix_check.check(v, mix or v + '.mix.json')]        # "비지엠왤케작음 ?", "왜 새로배경음악을까 ?"
        tp = level_out.true_peak(v); lo, hi = level_out.spread(v)   # "소리는 ?"
        if tp > -1: o.append(f'소리 최대 {tp:.1f}dBTP(-1 넘음)')
        if lo != lo: o.append('들리는 소리가 없음(-45LUFS 넘는 초가 0) — 원본 소리·배경음악이 빠졌다')
        if hi - lo > 9: o.append(f'장면별 소리 크기 차이 {hi - lo:.1f}dB(9 넘음)')
        return o
    make = E is not None and 'segments' in E and not E.get('renderer')  # make_short.py 편만(cues.json)
    def t_rank_list():
        try: _c = json.load(open(os.path.splitext(v)[0] + '.cues.json'))
        except Exception: _c = {}
        return [rank_list_fail(json.load(open(ep)), _c)]       # 12/09 "순위가 다 안 끝났는데 순위 텍스트가 없어지는 애들이 있다"
    def t_qa():
        r = run('python3', f'{D}/qa_short.py', v)
        return ['qa_short: ' + '; '.join(l.strip() for l in (r.stdout + r.stderr).splitlines() if '실패' in l)[:200]] if r.returncode else []
    def t_sub_face():
        r = run('python3', f'{D}/sub_face.py', 'check', v)      # 12/05 "자막위치가 진짜너무병신" — 자막이 눈·코 위
        last = (r.stdout.strip().splitlines() or [r.stderr.strip()[-160:] or 'sub_face 출력 없음'])[-1]   # 12/10 동시 실행 때 출력 없이 죽으면 IndexError로 gate가 멈췄다 → 실패로 적는다
        return ['자막이 얼굴 위: ' + last[:160]] if r.returncode else []
    def t_cover_face():
        r = run('python3', f'{D}/cover_face.py', 'check', v, '--ep', ep)   # 12/09 순위 목록·말풍선이 고양이 귀·팬 얼굴·아기 이마를 덮어 판정 3편 탈락
        return ['글자 상자가 머리 위: ' + '; '.join(l.strip() for l in r.stdout.strip().splitlines()[-4:])[:300]] if r.returncode else []
    def t_speech():                                             # 어느 렌더러든 컷은 문장 끝에서(12/05 "사람이 말을 하다가 말어", "항상 문장끝으로")
        r = run('python3', f'{D}/speech_snap.py', ep)
        return ['말 잘린 컷: ' + '; '.join(l.strip() for l in r.stdout.splitlines() if '한가운데' in l)[:200] + ' → speech_snap.py --fix'] if r.returncode else []
    def t_req():
        import req_checks                                       # 12/09 사이트 수정 요청 29건(references/fix-requests-1209.md) 기계 검사 13종
        return req_checks.check(v, E if E is not None else {}, os.path.basename(v).rsplit('.', 1)[0])
    tasks = [t_picture, t_layout, t_sound]
    if make: tasks += [t_rank_list, t_qa, t_sub_face, t_cover_face]   # 효과음 하나하나·순위 전환·자막·배경음악 끊김
    if E is not None: tasks.append(t_speech)
    tasks += [lambda: [faceless_fail(v, E)],                    # 12/06 얼굴 없는 컷
              lambda: [hangul_fail(v, E)],                      # 12/06 원본 한글 자막 남음
              lambda: [black_fail(v, E)],                       # 12/06 vb15 검은 화면
              lambda: [spot_dim_fail(v, E)],                    # 12/11 포맷 R 정지+스포트 딤 밝기(똥꾸뇨옹 6편 0.40~0.41배)
              lambda: [tail_fail(v, mix)],                      # 12/05 karina-santa 곡 중간 끊김
              lambda: [watermark_fail(v, E)],                   # 12/05 팬 직캠 워터마크
              lambda: [credit_overlap_fail(v, E)],              # 12/08 출처 줄이 제목과 겹침
              lambda: [box_cover_fail(v, E)],                   # 12/09 cm-refmorgan "자막으로 왜 화면 대부분을 가리지"
              lambda: [ui_zone_fail(v, E)],                     # 12/09 쇼츠 아래 UI 자리 자막(유튜브 공식 안전 영역)
              t_req]
    for ms in pmap(lambda t: t(), tasks, workers=len(tasks)):
        for m in ms: add(m)
    add(review_fail(v))                                         # "보내기 전에 봐"
    _e = json.load(open(ep)) if os.path.exists(ep) else {}
    # 서브에이전트 판정(verify.json)은 올리기 조건에서 뺐다(사용자 12/10 "판정빼버려": 판정 반복이 시간을 다 먹음, 소재는 사용자가 사이트에서 본다).
    # 블라인드 시험(--blind-ref·SHORTS_BLIND_REF)일 때만 판정을 본다. 얼굴·원본 글자·결말·자막은 위 기계 검사와 만든 세션의 장면판 확인(review.json)으로 본다.
    _blind = blind_ref or os.environ.get('SHORTS_BLIND_REF')
    if _blind:
        add(verify_fail(v, ch[1], need_ref=bool(isinstance(_e.get('source_urls'), dict) and _e['source_urls'].get('reference')), title=title_text(_e) if _e else None, blind_ref=_blind))
    return f


def report(v, f):
    print(('GATE PASS ' if not f else 'GATE FAIL ') + os.path.basename(v)); [print('  -', x) for x in f]
    [print('  경고(실패 아님):', x) for x in WARNS]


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
    if '--verify-prompt' in a:      # 판정자에게 줄 지시문(그대로 verify.json judge.prompt에 쓴다)
        # 12/10 상대경로로 뽑은 지시문은 verify.json video가 실제 경로와 달라 판정이 통째로 무효가 됐다(prank·babyjp) — 늘 절대경로
        ab = lambda p: os.path.abspath(p) if p else p
        v = ab(v)
        print(verify_prompt(opt('--viewer') or 'ko', v, ab(opt('--our-sheet')) or v + '.sheet.jpg', opt('--title') or '', ab(opt('--ref-sheet')))); return
    if '--sheet' in a:
        run('ffmpeg', '-v', 'error', '-y', '-i', v, '-vf', f'fps={16 / dur(v):.4f},scale=270:-1,tile=8x2', '-frames:v', '1', v + '.sheet.jpg')
        sheet_rec(v, v + '.sheet.jpg'); print(v + '.sheet.jpg', sha(v)); return
    f = check(v, opt('--ep'), opt('--mix'), opt('--blind-ref')); report(v, f); sys.exit(1 if f else 0)


if __name__ == '__main__': main()
