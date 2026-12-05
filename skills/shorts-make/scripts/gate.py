"""보내기 전 통합 검사. 렌더러와 상관없이 모든 편에 돈다. 하나라도 실패면 종료코드 1 → tg_send_video.sh가 안 보낸다.
쓰기: gate.py 영상 [--ep 에피소드.json] [--mix 기록]   /   gate.py --all 영상1 ... (다섯 채널이 다 있어야 통과)
      gate.py 영상 --sheet  → 눈으로 볼 장면판 <영상>.sheet.jpg (본 뒤 <영상>.review.json 작성)
검사마다 사용자 말을 옆에 적었다. 재미와 번역 자연스러움은 여기서 판정하지 못한다."""
import hashlib, json, os, re, subprocess, sys
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
REPO = '/Users/ram/programming/vibecoding/쇼츠'
# 채널 이름(파일 앞글자) → (채널, 보는 사람 언어)
CH = {'kp': ('연예인', 'en'), 'ce': ('연예인', 'en'), 'dr': ('연예인', 'en'), 'an': ('동물', 'en'), 'fr3': ('외국인3', 'en'),
      'vb': ('해외바이럴', 'ko'), 'gp': ('해외바이럴', 'ko'), 'nm': ('국뽕', 'ko'), 'via': ('Viral in Asia', 'en'),
      'jp': ('일본 채널', 'ja'),  # 12/05 "한국 영상을 일본에도 내는 채널"
      'cp': ('요즘것들', 'ko')}  # 12/05 쿠팡 파트너스 제품 쇼츠 채널 @yojeum-geotdeul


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


def check(v, ep=None, mix=None):
    f, name = [], os.path.basename(v).rsplit('.', 1)[0]
    ch = channel(name)
    if not ch: return [f'어느 채널인지 모름({name})']
    ep = ep or f'{REPO}/episodes/{name}.json'
    add = lambda x: f.append(x) if x else None
    if not os.path.exists(ep): add(f'설정 파일 없음: {ep}')
    else:
        e = json.load(open(ep))
        add(lang_fail(e, ch[1])); add(overlap_fail(e)); add(bgm_fail(e, name)); add(open_fail(e)); add(must_show_fail(e)); add(identity_fail(e))          # "외국인이보는거라며 근데왜 … 한국자막임 ?"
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
    make = os.path.exists(ep) and 'segments' in json.load(open(ep))
    if make:                                                    # 효과음 하나하나·순위 전환·자막·배경음악 끊김
        r = run('python3', f'{D}/qa_short.py', v)
        if r.returncode: add('qa_short: ' + '; '.join(l.strip() for l in (r.stdout + r.stderr).splitlines() if '실패' in l)[:200])
        r = run('python3', f'{D}/sub_face.py', 'check', v)       # 12/05 "자막위치가 진짜너무병신" — 자막이 눈·코 위
        if r.returncode: add('자막이 얼굴 위: ' + r.stdout.strip().splitlines()[-1][:160])
    if os.path.exists(ep):                                      # 어느 렌더러든 컷은 문장 끝에서(12/05 "사람이 말을 하다가 말어", "항상 문장끝으로")
        r = run('python3', f'{D}/speech_snap.py', ep)
        if r.returncode: add('말 잘린 컷: ' + '; '.join(l.strip() for l in r.stdout.splitlines() if '한가운데' in l)[:200] + ' → speech_snap.py --fix')
    add(review_fail(v))                                         # "보내기 전에 봐"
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
