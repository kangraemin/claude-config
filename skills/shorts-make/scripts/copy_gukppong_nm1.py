"""국뽕(대핫민국형: 위 검정 띠 제목 2줄 + 영상 + 구절 자막) 새 편 렌더러. 제목+영상 덩어리를 세로 가운데에 둔다.
사용: python3 copy_gukppong_nm1.py episodes/nm1-tongyeong-seafood.json [--out media/out/x.mp4]
JSON: src, src_w, src_h, crop{x,y,h}(원본에서 자를 영역, 폭은 video_h 비율로 자동), cx(자를 가운데 x), video_y, video_h,
 title[2](흰, 주황), title_y(1줄 중심), segs[{a,b}](원본 초), subs[{a,b,text}](원본 초), sub_y, loudnorm
"""
import argparse, json, os, re, subprocess, tempfile, shutil
from PIL import Image, ImageDraw, ImageFont
W, H, FPS = 1080, 1920, 30
FD = os.path.expanduser('~/Library/Fonts/')
BLACK, WHITE, ORANGE = (0, 0, 0, 255), (255, 255, 255, 255), (255, 140, 0, 255)


import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mix_check import fit, own_music, write


def fit_font(name, text, size, maxw, sw=0):
    d = ImageDraw.Draw(Image.new('L', (8, 8)))
    while size > 30:
        f = ImageFont.truetype(FD + name, size)
        b = d.textbbox((0, 0), text, font=f, stroke_width=sw)
        if b[2] - b[0] <= maxw: return f, b
        size -= 2
    return f, b


# 12/05 사용자 "자막위치가왜이래": 폰 유튜브는 아래 22%(y>1480)를 채널명·제목·구독 버튼이 덮고 양옆 약 100px을 잘라 간다.
# 어떤 글자도 y 1480 아래, x 110 안쪽·970 바깥으로 못 나가게 막는다(넘으면 렌더 거부).
SAFE_L, SAFE_R, SAFE_B, MAXW = 110, 970, 1480, 860


def draw_center(im, text, cy, fill, size, maxw, sw=0, name='Pretendard-Black.otf', box=None):
    maxw = min(maxw, MAXW - (2 * box['pad_x'] if box else 0))
    f, b = fit_font(name, text, size, maxw, sw)
    d = ImageDraw.Draw(im)
    x, y = (W - (b[2] - b[0])) / 2 - b[0], cy - (b[3] - b[1]) / 2 - b[1]
    if box:
        # 원본에 박힌 글자를 덮는 검정 박스(12/05 쿠팡 첫 편: 틱톡 원본 가운데 영어 한 단어 자막). min_w·h로 원본 글자보다 크게 잡는다.
        bw = max(b[2] - b[0] + 2 * box['pad_x'], box.get('min_w', 0)); bh = max(b[3] - b[1] + 2 * box['pad_y'], box.get('min_h', 0))
        d.rounded_rectangle(((W - bw) / 2, cy - bh / 2, (W + bw) / 2, cy + bh / 2), radius=box.get('r', 14), fill=tuple(box.get('fill', [0, 0, 0, 255])))
    d.text((x, y), text, font=f, fill=fill, stroke_width=sw, stroke_fill=(0, 0, 0, 255))
    l, t, r, bt = d.textbbox((x, y), text, font=f, stroke_width=sw)
    if l < SAFE_L or r > SAFE_R or bt > SAFE_B:
        raise SystemExit(f'글자가 안전 구역 밖: "{text}" x {l}-{r} (110~970), 아래 {bt} (1480 이하)')


def follow(sp, bgf, total, gain, below, rec, lerp):
    """말소리가 있는 구간(0.5초 창, 말소리 -35dB 초과)만 보고 음악을 말소리보다 below dB 작게 시간별로 맞춘다. 1초 간격 곡선(±12dB 한도)."""
    import numpy as np
    def dec(args):
        return np.frombuffer(subprocess.run(['ffmpeg', '-nostdin', '-v', 'error'] + args + ['-ac', '1', '-ar', '44100', '-f', 'f32le', '-'], capture_output=True).stdout, dtype=np.float32)
    s = dec(['-i', sp]); n = len(s); b = dec(['-stream_loop', '-1', '-i', bgf, '-t', f'{n / 44100:.3f}'])[:n]
    b = b * 10 ** (gain / 20); w = 22050
    db = lambda x: 10 * np.log10(float(np.mean(x ** 2)) + 1e-12)
    rows = [((i + w / 2) / 44100, db(s[i:i + w]), db(b[i:i + w])) for i in range(0, n - w + 1, w)]
    act = [(t, a - c) for t, a, c in rows if a > -35]
    pts = []
    for tk in np.arange(0, total + 2, 1.0):
        near = [d for t, d in act if abs(t - tk) <= 0.8]
        pts.append((float(tk), float(np.clip(np.mean(near) - below, -12, 12)) if near else (pts[-1][1] if pts else 0.0)))
    expr = lerp([(round(t, 2), round(v, 2)) for t, v in pts], 't')
    after = float(np.mean([d - np.interp(t, [x for x, _ in pts], [v for _, v in pts]) for t, d in act]))
    cur = lambda t: float(np.interp(t, [x for x, _ in pts], [v for _, v in pts]))
    for r0, r1 in [(0, 5.4), (5.4, 13.3), (13.3, 18.1), (18.1, 33.1), (33.1, 47.1)]:
        z = [d - cur(t) for t, d in act if r0 <= t < r1]
        if z: print(f'  음악 측정 {r0:.1f}-{r1:.1f}초: 말소리-음악 평균 {np.mean(z):.1f}dB (최소 {min(z):.1f}, 최대 {max(z):.1f}, 표준편차 {np.std(z):.1f}, 창 {len(z)}개)')
    print(f'음악 시간별 보정(말소리 구간 평균 차 {np.mean([d for _, d in act]):.1f}dB -> {after:.1f}dB)')
    return f"volume='{gain_to_expr(gain, expr)}':eval=frame", dict(speech_lufs=rec['speech_lufs'], bgm_lufs=round(rec['speech_lufs'] - after, 2))


def gain_to_expr(gain, expr):
    return f"pow(10,({gain:.2f}+({expr}))/20)"



def main():
    ap = argparse.ArgumentParser(); ap.add_argument('json'); ap.add_argument('--out'); a = ap.parse_args()
    __import__('sys').path.insert(0, '/Users/ram/.claude/skills/shorts-make/scripts')
    __import__('std_av').ensure_segments(a.json)   # 12/10 짧은 컷 정리·끝 컷은 목소리 멎는 곳까지(35 "맨끝에 말이 좀 짤린다")
    __import__('speech_snap').ensure(a.json)  # 컷은 항상 문장 끝에서(12/05)
    p = json.load(open(a.json)); out = a.out or f"media/out/{p['id']}.mp4"
    tmp = tempfile.mkdtemp(prefix='nm_')
    vy, vh = p['video_y'], p['video_h']
    # 제목 띠(영상 내내 고정)
    hd = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ImageDraw.Draw(hd).rectangle((0, 0, W, vy), fill=BLACK)
    ty = p['title_y']
    draw_center(hd, p['title'][0], ty, WHITE, 78, MAXW)
    draw_center(hd, p['title'][1], ty + 112, ORANGE, 78, MAXW)
    if p.get('note'):  # 제목 띠 안 작은 한 줄(예: 쿠팡 파트너스 수수료 고지)
        nt = p['note']; draw_center(hd, nt['text'], nt['y'], tuple(nt.get('color', [170, 170, 170, 255])), nt.get('size', 30), MAXW, name='Pretendard-Medium.otf')
    seg_cr = any(s.get('credit') for s in p['segs'])   # 12/11 편 안 원본이 여러 개면 구간마다 출처 줄을 바꿔 띄운다(고정 한 줄은 안 그림)
    if p.get('credit') and not seg_cr:  # 12/08 사용자 "출처 정확히 적어": 제목 바로 밑·영상 칸 바로 위 가운데 한 줄(거의 불투명 흰색, 12/08 '아래는 안 보임')
        cs = p.get('credit_sub')  # 12/10 사용자 "출처 밑에 텍스트로 ( 한국 자율주행 버스 여러분도 알고계셧나요 ? ) 뭐이런거 추가": 출처 한 줄 밑·영상 바로 위에 질문 한 줄
        draw_center(hd, p['credit'], p.get('credit_y', vy - (84 if cs else 32)), (255, 255, 255, 250), p.get('credit_size', 32), MAXW, name='Pretendard-Medium.otf')
        if cs: draw_center(hd, cs, vy - 34, (255, 255, 255, 255), p.get('credit_sub_size', 40), MAXW, name='Pretendard-ExtraBold.otf')
    hp = os.path.join(tmp, 'hd.png'); hd.save(hp)
    # 출력 시각 매핑
    segs, acc, mp = p['segs'], 0.0, []
    for s in segs:
        mp.append((s['a'], s['b'], acc)); acc += s['b'] - s['a']
    # 12/05 사용자 "맨끝마무리가 개같은데": 원본이 말 끝나자마자 끊겨 툭 잘렸다. end_hold초 동안 마지막 장면을 멈춰 두고 배경음악이 줄어들며 끝낸다.
    hold = p.get('end_hold', 0)
    total = acc + hold
    def to_out(t):
        for a0, b0, o in mp:
            if a0 - 1e-6 <= t <= b0 + 1e-6: return o + t - a0
        raise SystemExit(f'자막 시각 {t}가 구간 밖')
    items = []
    if seg_cr:
        for i, (s, (a0, b0, o)) in enumerate(zip(segs, mp)):
            im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            draw_center(im, s.get('credit') or p.get('credit'), p.get('credit_y', vy - 32), (255, 255, 255, 250), p.get('credit_size', 32), MAXW, name='Pretendard-Medium.otf')
            f = os.path.join(tmp, f'cr{i}.png'); im.save(f)
            items.append((f, o, (total + 0.034) if i == len(segs) - 1 else o + (b0 - a0)))
    for i, s in enumerate(p['subs']):
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        draw_center(im, s['text'], s.get('sub_y', p.get('sub_y', 1350)), WHITE, p.get('sub_size', 76), MAXW, sw=0 if p.get('sub_box') else 7,
                    name='Pretendard-ExtraBold.otf', box=p.get('sub_box'))
        f = os.path.join(tmp, f's{i}.png'); im.save(f)
        e = to_out(s['b']); e = (acc if (p.get('end_text') or p.get('end_card')) else total) if hold and e >= acc - 0.05 else e   # 마지막 자막은 멈춘 장면 끝까지(end_text가 있으면 그 전까지)
        items.append((f, to_out(s['a']), e))
    # 12/05 사용자 "주제가뭔지맞춰보라며": 원본이 퀴즈를 내고 답 없이 끝났다. end_text는 멈춘 끝 장면(hold)에 크게 띄우는 답.
    if p.get('end_text') and hold:
        et = p['end_text']; im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        draw_center(im, et['text'], et.get('y', p.get('sub_y', 1350)), tuple(et.get('color', [255, 214, 0, 255])), et.get('size', 84), MAXW, sw=0,
                    name='Pretendard-ExtraBold.otf', box=et.get('box', p.get('sub_box')))
        fe = os.path.join(tmp, 'end.png'); im.save(fe); items.append((fe, acc, total + 0.034))
    # 12/10 사용자 "맨끝에 실제 서울 자율운행버스에대한정보 사진 한장으로 … 효과음내면서 보여주고 끝내 사람들읽을수있게"(nm22 수정 35).
    # end_card{image, sfx, sfx_db}: 멈춘 끝 장면(hold) 동안 1080x1920 정보 카드 한 장을 화면 전체에 띄우고 뜨는 순간 효과음 하나. 글자는 확인된 사실만 그림에 굽는다.
    ec = p.get('end_card')
    if ec and hold:
        ci = Image.open(ec['image']).convert('RGBA').resize((W, H)); fcard = os.path.join(tmp, 'card.png'); ci.save(fcard)
        items.append((fcard, acc, total + 0.034))
    # 12/05 사용자 "첨에 텍스트 촤라락 나올 땐 텍스트 나오는 소리만 나오는 것도 괜찮은 듯"(참고 ahi3-EpO1MI 0~1.5초·6.5초).
    # intro{text, dur, reveal, y, sfx}: 처음 dur초 동안 빨간 상자 글자를 reveal초에 걸쳐 한 글자씩 펼치고, 그동안 원본 소리는 끄고 글자 소리만 낸다.
    # 글자 소리는 참고 0.4초를 ref_sfx_match로 맞춘 1위 textpop_1(점수 0.87). 끝난 뒤 원본 소리가 돌아온다.
    intro = p.get('intro'); ticks = []
    if intro:
        idur, rv = intro.get('dur', 1.6), intro.get('reveal', 1.0)
        for s in p['subs']:
            if to_out(s['a']) < idur - 0.05:
                raise SystemExit(f"intro {idur}초 동안 원본 소리를 끄는데 자막 '{s['text']}'이 {to_out(s['a']):.2f}초에 시작함(말소리가 꺼진 채 자막만 나옴)")
        txt = intro['text']; n = len(txt); steps = list(range(1, n + 1))
        iy = intro.get('y', vy + 110)
        for k in steps:
            im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            f, bb = fit_font('Pretendard-Black.otf', txt, intro.get('size', 62), MAXW - 40)
            d = ImageDraw.Draw(im); tw = bb[2] - bb[0]; th_ = bb[3] - bb[1]
            x0 = (W - tw) / 2
            kb = d.textbbox((0, 0), txt[:k], font=f)   # 상자도 글자와 함께 늘어난다(참고 ahi3 0~1초)
            d.rectangle((x0 - 22, iy - th_ / 2 - 16, x0 + (kb[2] - bb[0]) + 22, iy + th_ / 2 + 16), fill=(200, 16, 24, 235))
            d.text((x0 - bb[0], iy - th_ / 2 - bb[1]), txt[:k], font=f, fill=WHITE)
            fp = os.path.join(tmp, f'in{k}.png'); im.save(fp)
            t0 = rv * (k - 1) / n; t1 = rv * k / n if k < n else idur
            items.append((fp, t0, t1 + 0.034))
            if txt[k - 1].strip() and (k - 1) % intro.get('tick_every', 2) == 0: ticks.append(t0)
    # 12/08 사용자 "뒤에 좀 더 내용싣자 저런내용은 한국인도 잘 모를거같은데"(nm22): 대사 빈 구간에 상황을 짚는 한국어 내레이션.
    # seg.narr: ["문장", ...] 또는 [{"text","at"}] — 그 구간 시작+narr_at(기본 0.1)초부터 차례로 읽는다. 구간 길이를 넘으면 렌더 거부.
    # 목소리는 make_short.py와 같은 edge-tts(narr_voice 기본 ko-KR-InJoonNeural, narr_rate 기본 +12%), 숫자는 tts_guard.fix.
    # 자막은 노랑 큰 글씨 검정 테두리(참고 요즘한국 OhQktPfokrE 내레이션 자막), 구간에 narr_box를 주면 원본에 박힌 글자를 박스로 덮는다.
    narr_items = []
    if any(s.get('narr') for s in segs):
        import asyncio, hashlib
        sys.path.insert(0, os.path.expanduser('~/programming/vibecoding/my-sns/drafts/src'))
        import tts_guard as tgd, edge_tts
        nvoice, nrate = p.get('narr_voice', 'ko-KR-InJoonNeural'), p.get('narr_rate', '+12%')
        ndir = os.path.join(os.path.dirname(os.path.abspath(out)), '.narr_cache'); os.makedirs(ndir, exist_ok=True)
        for i, s in enumerate(segs):
            o0 = mp[i][2]; t = o0 + s.get('narr_at', 0.1); seg_end = o0 + s['b'] - s['a']
            for ln in s.get('narr') or []:
                ln = ln if isinstance(ln, dict) else {'text': ln}
                spoken = tgd.fix(ln['text'])
                key = hashlib.md5(f"{nvoice}|{nrate}|{spoken}".encode()).hexdigest()[:12]
                wav = os.path.join(ndir, key + '.wav')
                if not os.path.exists(wav):
                    raw = os.path.join(tmp, key + '.mp3')
                    asyncio.run(edge_tts.Communicate(spoken, nvoice, rate=nrate).save(raw))
                    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-af', 'silenceremove=start_periods=1:start_threshold=-45dB,areverse,'
                                    'silenceremove=start_periods=1:start_threshold=-45dB,areverse', '-ar', '44100', '-ac', '2', wav], check=True)
                dd = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', wav], capture_output=True, text=True).stdout)
                if 'at' in ln: t = o0 + ln['at']
                if t + dd > seg_end + 0.02:
                    raise SystemExit(f"내레이션 '{ln['text']}' {dd:.2f}초가 구간 {i} 끝({seg_end - o0:.2f}초)을 넘음 — 구간을 늘리거나 문장을 줄인다")
                # 자막 조각: 쉼표·말줄임 또는 가운데 띄어쓰기에서 나눠 글자 수 비율로 띄운다
                txt = ln['text']; parts = [x.strip() for x in re.split(r'(?<=,)\s+', txt) if x.strip()]
                out_parts = []
                for x in parts:
                    if len(x) > p.get('narr_chunk', 15):
                        sp_ = [k for k, c in enumerate(x) if c == ' ']; m = min(sp_, key=lambda k: abs(k - len(x) / 2)) if sp_ else None
                        out_parts += [x[:m], x[m + 1:]] if m else [x]
                    else: out_parts.append(x)
                tot = sum(len(x) for x in out_parts); tc = t
                for k, x in enumerate(out_parts):
                    td = dd * len(x) / tot; im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                    draw_center(im, x, s.get('narr_y', p.get('narr_y', p.get('sub_y', 1350))), (255, 221, 0, 255), p.get('narr_size', 72), MAXW,
                                sw=7, name='Pretendard-ExtraBold.otf', box=s.get('narr_box'))
                    fp = os.path.join(tmp, f'n{i}_{len(narr_items)}_{k}.png'); im.save(fp)
                    e_ = seg_end if k == len(out_parts) - 1 and ln is (s.get('narr') or [None])[-1] else tc + td - 0.034  # 다음 조각과 겹치지 않게(겹치면 두 자막이 포개져 깜빡임, nm23 v5 판정)
                    items.append((fp, tc, min(seg_end, e_) + 0.034)); tc += td
                narr_items.append(dict(f=wav, t=round(t, 3), d=round(dd, 3), text=ln['text'], spoken=spoken, seg=i))
                t += dd + 0.15
            if s.get('narr_box') and s.get('narr'):   # 내레이션 사이 빈틈에도 원본 글자를 덮는다
                im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); bx = s['narr_box']; cy = s.get('narr_y', p.get('narr_y', p.get('sub_y', 1350)))
                ImageDraw.Draw(im).rounded_rectangle(((W - bx.get('min_w', W)) / 2, cy - bx.get('min_h', 120) / 2, (W + bx.get('min_w', W)) / 2, cy + bx.get('min_h', 120) / 2),
                                                    radius=bx.get('r', 14), fill=tuple(bx.get('fill', [0, 0, 0, 255])))
                fp = os.path.join(tmp, f'nb{i}.png'); im.save(fp); items.insert(0, (fp, o0, seg_end + 0.034))
    def lerp(pts, T):
        e = f'{pts[-1][1]:.2f}'
        for (t0, v0), (t1, v1) in reversed(list(zip(pts, pts[1:]))):
            e = f"if(lt({T},{t1}),{v0:.2f}+({v1 - v0:.2f})*({T}-{t0})/{t1 - t0:.4f},{e})"
        return f"if(lt({T},{pts[0][0]}),{pts[0][1]:.2f},{e})"
    inputs = ['-i', p['src'], '-loop', '1', '-framerate', str(FPS), '-i', hp]
    # seg.top_file{path, t0}: 위쪽 칸을 미리 손본 영상(영수증 안정화 클립)으로 대신한다. t0 = 그 파일 첫 프레임의 원본 초
    topidx = {}
    for i, s in enumerate(segs):
        if s.get('top_file'): topidx[i] = 2 + len(topidx); inputs += ['-i', s['top_file']['path']]
    fc, vl, al = [], [], []
    for i, s in enumerate(segs):
        # 선택 항목(없으면 예전과 똑같이 동작): seg.crop{x_center,y,h}, seg.video_h(영상 높이, 모자란 칸은 검정),
        # seg.keys[[원본초, x_center, (y)]](카메라 따라가기, 선형), seg.mask{w,h,a,b,keys[[원본초, 가릴 가운데 x, y]]}(검정 가림 상자)
        c = {**p['crop'], **s.get('crop', {})}; ch = c['h']; vhs = s.get('video_h', vh)
        cw = round(ch * W / vhs); sc = W / cw
        d = s['b'] - s['a']; vs = s.get('vsrc', s['a']); T = f"(t+{vs})"
        if s.get('keys'):
            ks = s['keys']
            xe = f"max(0,min({lerp([(k[0], k[1] - cw / 2) for k in ks], T)},{p['src_w']}-{cw}))"
            ye = lerp([(k[0], k[2] if len(k) > 2 else c['y']) for k in ks], T)
            cx_s = None
        else:
            nx = c.get('x_center'); cx0 = max(0, min(p['src_w'] - cw, int(nx - cw / 2)))
            xe, ye = str(cx0), str(c['y'])
        ms = s.get('mask')
        sc_tail = f"scale={W}:{vhs}:flags=lanczos"
        if i in topidx:
            t0 = s['a'] - s['top_file']['t0']
            fc.append(f"[{topidx[i]}:v]trim={t0:.3f}:{t0 + d:.3f},setpts=PTS-STARTPTS,fps={FPS},scale={W}:{vhs}:flags=lanczos[vp{i}]")
            src_v = f'[vp{i}]'
        elif ms:
            mw, mh = round(ms['w'] * sc), round(ms['h'] * sc)
            mx = lerp([(k[0], k[1]) for k in ms['keys']], T); my = lerp([(k[0], k[2]) for k in ms['keys']], T)
            fc.append(f"[0:v]trim={vs}:{vs + d:.3f},setpts=PTS-STARTPTS,fps={FPS},crop={cw}:{ch}:x='{xe}':y='{ye}',{sc_tail}[vm{i}]")
            fc.append(f"color=black:s={mw}x{mh}:r={FPS}:d={d + 0.5:.3f}[mk{i}]")
            fc.append(f"[vm{i}][mk{i}]overlay=x='(({mx})-{ms['w'] / 2}-({xe}))*{sc:.5f}':y='(({my})-{ms['h'] / 2}-({ye}))*{sc:.5f}':"
                      f"eval=frame:enable='between({T},{ms['a']},{ms['b']})':shortest=1[vp{i}]")
            src_v = f'[vp{i}]'
        else:
            fc.append(f"[0:v]trim={vs}:{vs + d:.3f},setpts=PTS-STARTPTS,fps={FPS},crop={cw}:{ch}:x='{xe}':y='{ye}',{sc_tail}[vp{i}]")
            src_v = f'[vp{i}]'
        if s.get('split'):
            # 위 vhs 높이는 영수증, 아래 (슬롯-vhs)는 같은 원본의 음식 장면(흐림·검정 없음). split{vsrc, crop{x_center,y,h}}
            sp_ = s['split']; bh = vh - vhs; bc = sp_['crop']; bch = bc['h']; bcw = round(bch * W / bh)
            bx = max(0, min(p['src_w'] - bcw, int(bc['x_center'] - bcw / 2))); bv = sp_['vsrc']
            fc.append(f"{src_v}setsar=1[vt{i}]")
            fc.append(f"[0:v]trim={bv}:{bv + d:.3f},setpts=PTS-STARTPTS,fps={FPS},crop={bcw}:{bch}:x={bx}:y={bc['y']},scale={W}:{bh}:flags=lanczos,setsar=1[vb{i}]")
            fc.append(f"[vt{i}][vb{i}]vstack=inputs=2[v{i}]")
        else:
            pad = f",pad={W}:{vh}:0:{0 if s.get('pad_top') else (vh - vhs) // 2}:black" if vhs < vh else ''
            fi_ = f",fade=t=in:st=0:d={s['fade_in']}:color=black" if s.get('fade_in') else ''   # 12/11 seg.fade_in(초): 클립이 바뀌는 컷에 검정에서 올라오는 짧은 전환(장면 전환 검사가 컷을 못 잡을 만큼 비슷한 두 장면 사이)
            fc.append(f"{src_v}setsar=1{pad},setsar=1{fi_}[v{i}]")
        # 시간이 이어진 구간(앞 b == 뒤 a)은 소리 페이드를 넣지 않는다(소리 끊김 방지)
        fi = '' if i > 0 and abs(segs[i - 1]['b'] - s['a']) < 1e-6 else ',afade=t=in:d=0.02'
        fo = '' if i + 1 < len(segs) and abs(segs[i + 1]['a'] - s['b']) < 1e-6 else f",afade=t=out:st={d - 0.02:.3f}:d=0.02"
        gn = f",volume={s['gain_db']}dB" if s.get('gain_db') else ''   # 12/11 seg.gain_db: 원본 말소리가 유독 작은 구간만 올린다(없으면 예전과 같음)
        fc.append(f"[0:a]atrim={s['a']}:{s['b']},asetpts=PTS-STARTPTS,aresample=44100,aformat=channel_layouts=stereo{gn}{fi}{fo}[a{i}]")
        vl.append(f'[v{i}]'); al.append(f'[a{i}]')
    fc.append(''.join(x + y for x, y in zip(vl, al)) + f'concat=n={len(segs)}:v=1:a=1[cv0][ca0]')
    fc.append(f"[cv0]tpad=stop_mode=clone:stop_duration={hold:.3f}[cv];[ca0]apad=pad_dur={hold:.3f}[ca]")
    fc.append(f'color=black:s={W}x{H}:r={FPS}:d={total:.3f}[bg];[bg][cv]overlay=0:{vy}:shortest=1[l0];[l0][1:v]overlay=0:0:shortest=1[l1]')
    last = '[l1]'
    for j, (f, t0, t1) in enumerate(items):
        inputs += ['-i', f]
        fc.append(f"{last}[{j + 2 + len(topidx)}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1 - 0.034:.3f})'[o{j}]"); last = f'[o{j}]'
    af = p.get('loudnorm')
    ca = '[ca]'
    mix_rec, ratio = None, 0.0
    if True:
        # 12/03 사용자 "전복 먹는 일본아저씨 영상 비지엠왤케작음 ?": -15dB 고정+사이드체인이라 안 들렸다.
        # 11/07 지시(목소리보다 약 5dB만 작게)대로 말소리·음악 크기(LUFS)를 각각 재서 bgm_below(기본 5)dB 차이로 깐다. 말할 때 더 줄이지 않는다.
        bgf = p.get('bgm', 'episodes/assets/bgm-monkeys-spinning-monkeys.mp3')
        sp = os.path.join(tmp, 'sp.wav')
        sel = '+'.join(f"between(t,{s['a']},{s['b']})" for s in segs)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', p['src'], '-vn', '-af', f"aselect='{sel}',asetpts=N/SR/TB", sp], check=True)
        ratio = own_music(sp, total)
        if narr_items:
            # 내레이션 구간은 원본 소리를 narr_duck배로 줄이고, 내레이션은 원본 말소리보다 narr_rel dB 크게 맞춘다.
            from mix_check import lufs as _lufs
            s_l = _lufs(sp, total); target = s_l + p.get('narr_rel', 5)
            spans = sorted({n['seg'] for n in narr_items})
            expr = '+'.join(f"between(t,{mp[k][2]:.3f},{mp[k][2] + segs[k]['b'] - segs[k]['a']:.3f})" for k in spans)
            fc.append(f"{ca}volume='if({expr},{p.get('narr_duck', 0.25)},1)':eval=frame[cdk]")
            nl = []
            for j, n in enumerate(narr_items):
                g = target - _lufs(n['f'], n['d'] + 1)
                ni = inputs.count('-i'); inputs += ['-i', n['f']]; ms_ = int(n['t'] * 1000)
                fc.append(f"[{ni}:a]aresample=44100,aformat=channel_layouts=stereo,volume={g:.2f}dB,adelay={ms_}|{ms_}[nr{j}]"); nl.append(f'[nr{j}]')
                n['gain_db'] = round(g, 2)
            fc.append('[cdk]' + ''.join(nl) + f"amix=inputs={len(nl) + 1}:normalize=0:duration=first[cnr]")
            ca = '[cnr]'
            json.dump(dict(speech_lufs=round(s_l, 2), narr_target_lufs=round(target, 2), duck=p.get('narr_duck', 0.25), items=narr_items),
                      open(out + '.narr.json', 'w'), ensure_ascii=False, indent=1)
    # 12/05 사용자 "놀람민국 저거 브금 넣으니까 존나 번잡한데": 원본 음악 31%에 말소리까지 있는데 우리 음악을 또 깔아 세 겹이 됐다.
    # 원본에 음악이 25% 이상 깔려 있으면 우리 음악을 끈다. "bgm": null이면 항상 끈다.
    th = 0.0 if p.get('bgm', '') is None or p.get('bgm_mode') == 'off' else p.get('bgm_off_ratio', 0.25)
    if ratio >= th:
        print(f'원본 음악 {ratio:.0%} → 우리 배경음악 끔'); mix_rec = dict(bgm_off='원본 음악', off_ratio=th)
    else:
        gain, mix_rec = fit(sp, bgf, total, p.get('bgm_below', 5))
        bi = inputs.count("-i")
        inputs += ['-stream_loop', '-1', '-i', bgf]
        vol = f"volume={gain:.2f}dB"
        if p.get('bgm_follow'):
            vol, mix_rec = follow(sp, bgf, total, gain, p.get('bgm_below', 5), mix_rec, lerp)
        # bgm_mode: full(기본, 처음부터) | late(처음엔 원본 소리만, bgm_in초부터 음악, 12/05 "브금 안 넣다가 넣는 것도 괜찮고") | off
        bin_ = 0.0
        if p.get('bgm_mode') == 'late':
            bin_ = p.get('bgm_in', intro.get('dur', 1.6) if intro else segs[0]['b'] - segs[0]['a'])
            mix_rec['bgm_in'] = round(bin_, 2)
        fc.append(f"[{bi}:a]aresample=44100,aformat=channel_layouts=stereo,{vol},"
                  f"atrim=0:{total:.3f},afade=t=in:st={bin_:.3f}:d={0.3 if not bin_ else 0.6},afade=t=out:st={total - 1.2:.3f}:d=1.2[bgd];"
                  f"{ca}[bgd]amix=inputs=2:normalize=0:duration=first[cam]")
        ca = '[cam]'
    if intro:
        idur = intro.get('dur', 1.6)
        sfx = intro.get('sfx', 'episodes/assets/sfx/textpop_1.mp3')
        ti = inputs.count('-i'); inputs += ['-i', sfx]
        fc.append(f"{ca}volume=0:enable='lt(t,{idur:.3f})',afade=t=in:st={idur:.3f}:d=0.08[cmu]")
        fc.append(f"[{ti}:a]aresample=44100,aformat=channel_layouts=stereo,volume={intro.get('sfx_db', 6)}dB,asplit={len(ticks)}" + ''.join(f'[tk{j}]' for j in range(len(ticks))))
        for j, t in enumerate(ticks):
            ms = int(t * 1000); fc.append(f"[tk{j}]adelay={ms}|{ms}[tkd{j}]")
        fc.append('[cmu]' + ''.join(f'[tkd{j}]' for j in range(len(ticks))) + f"amix=inputs={len(ticks) + 1}:normalize=0:duration=first[cin]")
        ca = '[cin]'
        mix_rec['intro'] = dict(dur=idur, ticks=len(ticks))
    if ec and hold:
        ei = inputs.count('-i'); inputs += ['-i', ec.get('sfx', 'episodes/assets/sfx/ding_0.mp3')]; ms = int(acc * 1000)
        fc.append(f"[{ei}:a]aresample=44100,aformat=channel_layouts=stereo,volume={ec.get('sfx_db', 0)}dB,adelay={ms}|{ms}[ecs];{ca}[ecs]amix=inputs=2:normalize=0:duration=first[cec]")
        ca = '[cec]'; mix_rec['end_card'] = dict(t=round(acc, 2), sfx=ec.get('sfx', 'episodes/assets/sfx/ding_0.mp3'))
    fc.append(f"{ca}alimiter=limit=0.95:level=false:attack=1:release=50[fa]")   # 음량은 렌더 뒤 2-pass(std_av.finalize), 12/10
    os.makedirs(os.path.dirname(out), exist_ok=True)
    scr = os.path.join(tmp, 'fc.txt'); open(scr, 'w').write(';\n'.join(fc))
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-/filter_complex', scr, '-map', last, '-map', '[fa]',
                        '-t', f'{total:.3f}', '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-fps_mode', 'cfr',
                        '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                        '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', out], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-1500:])
    mix_rec['std'] = __import__('std_av').finalize(out, I=float(af) if af else -14.0)
    mix_rec.setdefault('off_ratio', th)
    write(out, total, ratio, mix_rec); shutil.rmtree(tmp, ignore_errors=True); print(out, f'{total:.1f}s')


if __name__ == '__main__':
    main()
