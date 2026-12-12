#!/usr/bin/env python3
"""속마음 더빙(dub) 렌더러: 한 원본을 원본 순서대로 짧게 끊고, 동물 속마음·사람 대사·해설 상자·끝 카드를 말·사건 순간에 맞춰 이어 붙인다.
참고 DZhUK7c21xM(EARTH GIRL 105만, 사용자 12/09 "자막 타이밍, 효과음, 자막 위치, 나레이션 타이밍 등 아주 좋음"), 실측은 쇼츠 레포 docs/ref-earthgirl/분석.md.
쓰기: python3 build_dub.py episodes/<편>.json [--out 완성.mp4]
편 설정
  source, out, title[2], title_colors[2], credit, crop_y(원본에서 잘라 낼 위쪽 px, 영상 칸 390~1920)
  segments[{..., gamma, compare:{still, zoom, main:top|bottom, labels:[[글,색],[글,색]]}}]  gamma는 어두운 털 밝힘, compare는 위아래 비교(다른 순간 한 장 정지 + 칸 이름표)
  segments[{src:[a,b], zoom:[z, cx, cy], speed}]   원본 초. zoom은 원본 좌표 중심으로 확대(컷 순간 펀치 인), speed 0.5~1은 슬로. 같은 원본 구간을 두 번 적으면 되감기 반복
  narr{text, voice, rate, at, chunk, duck}  처음 내레이션(TTS). 낱말 시각으로 1~2낱말씩 자막을 만들어 subs 앞에 넣는다(style narr)
  subs[{t0,t1,text,style,x,y,color,size,shake}]  완성본 초. style: narr|think|voice|situ|note|final
  sfx[{t,file}]  완성본 초. 크기는 sfx_level로 그 순간 말소리보다 4dB 작게(final·note 첫 효과음도 같음)
  bgm, bgm_why   음악은 mix_check.fit로 말소리보다 5dB 작게, 원본 자체 배경 50% 이상이면 끈다
"""
import json, os, subprocess, sys, asyncio, tempfile
from PIL import Image, ImageDraw, ImageFont
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
REPO = os.path.expanduser('~/programming/vibecoding/쇼츠')
F = os.path.expanduser('~/Library/Fonts/')
VY, VH = 390, 1530
STY = {   # 참고 실측(분석.md 5절): 글꼴 크기·색·테두리
    'narr':  dict(font='Pretendard-Black.otf', size=84, color=(255, 255, 255), stroke=9, y=1200),   # 쇼츠 아래 UI 자리(아래 672px) 위로(gate 안전 영역)
    'think': dict(font='Jua-Regular.ttf', size=96, color=(153, 239, 61), stroke=9, y=700),
    'voice': dict(font='Pretendard-ExtraBold.otf', size=82, color=(249, 130, 9), stroke=8, y=1180),
    'situ':  dict(font='Pretendard-ExtraBold.otf', size=50, color=(237, 187, 86), stroke=6, y=1090),
    'note':  dict(font='Pretendard-Medium.otf', size=62, color=(255, 255, 255), stroke=0, y=1150, box=True),
    'final': dict(font='Pretendard-ExtraBold.otf', size=66, color=(245, 44, 25), stroke=0, y=1150, box=True),
}


def font(n, s): return ImageFont.truetype(n if os.path.isabs(n) else F + n, s)
JA = '/System/Library/Fonts/ヒラギノ角ゴシック W9.ttc', '/System/Library/Fonts/ヒラギノ角ゴシック W8.ttc', 'MPLUSRounded1c-ExtraBold.ttf'   # 일본 채널(lang ja): Pretendard·Jua에는 가나가 없다(make_short.py와 같은 히라기노)
def run(*a): return subprocess.run(a, check=True, capture_output=True, text=True)
def dur(f): return float(run('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f).stdout)


async def _tts(text, voice, rate, path):
    import edge_tts
    c = edge_tts.Communicate(text, voice, rate=rate, boundary='WordBoundary'); words = []
    with open(path, 'wb') as fo:
        async for ch in c.stream():
            if ch['type'] == 'audio': fo.write(ch['data'])
            elif ch['type'] == 'WordBoundary': words.append((ch['offset'] / 1e7, (ch['offset'] + ch['duration']) / 1e7, ch['text']))
    return words


def narr_subs(n, words, end):
    """낱말 시각으로 chunk 낱말씩 자막. 말이 시작하는 순간 뜨고 다음 조각 시작까지 남는다(참고 0.0·0.4·0.9초, 끝은 말 끝+0.2초)."""
    k = n.get('chunk', 2); at = n.get('at', 0); out = []
    for i in range(0, len(words), k):
        g = words[i:i + k]
        out.append(dict(t0=round(at + g[0][0], 2), text=n.get('join', ' ').join(w[2] for w in g), style='narr', auto='narr', **({'y': n['y']} if n.get('y') else {})))
    for a, b in zip(out, out[1:]): a['t1'] = b['t0']
    out[-1]['t1'] = round(at + end + 0.2, 2)
    if n.get('hi'): out[-1]['color'] = n['hi']    # 마지막 조각(역대급 상황인데) 강조색, 참고 빨강·주황
    return out


def label_png(labels, W, i):
    """비교 화면(compare) 위·아래 칸 왼쪽 위 이름표와 가운데 흰 줄."""
    im = Image.new('RGBA', (1080, VH), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = font('Pretendard-Black.otf', 66)
    d.rectangle([0, VH // 2 - 4, 1080, VH // 2 + 4], fill=(255, 255, 255, 255))
    for k, (txt, col) in enumerate(labels):
        d.text((36, k * (VH // 2) + 34), txt, font=f, fill=tuple(col), anchor='la', stroke_width=8, stroke_fill=(0, 0, 0))
    p = f'{W}/lab_{i}.png'; im.save(p); return p


def text_png(s, W):
    st = dict(STY[s.get('style', 'think')]); st.update({k: s[k] for k in ('size', 'color', 'y', 'x', 'font', 'stroke') if k in s})
    col = tuple(st['color']); f = font(st['font'], st['size']); lines = s['text'].split('|')
    im = Image.new('RGBA', (1080, 1920), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x = st.get('x', 540); lh = int(st['size'] * 1.28); y0 = st['y'] - lh * (len(lines) - 1) / 2
    for i, ln in enumerate(lines):
        y = y0 + i * lh; w = d.textlength(ln, font=f)
        x_ = min(max(x, w / 2 + 40), 1040 - w / 2)    # 화면 밖으로 안 나가게
        if st.get('box'):   # 참고 해설 상자: 줄마다 글자에 맞는 검정 상자, 얇은 흰 글씨(끝 카드는 빨강)
            d.rectangle([x_ - w / 2 - 22, y - lh / 2 + 4, x_ + w / 2 + 22, y + lh / 2 - 4], fill=(0, 0, 0, 235))
            d.text((x_, y), ln, font=f, fill=col, anchor='mm')
        else:
            d.text((x_, y), ln, font=f, fill=col, anchor='mm', stroke_width=st['stroke'], stroke_fill=(0, 0, 0))
    p = f"{W}/s_{abs(hash((s['t0'], s['text']))) % 10**8}.png"; im.save(p); return p


def main():
    ep = sys.argv[1]; e = json.load(open(ep)); W = tempfile.mkdtemp(prefix='dub_')
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else e['out']
    src = e['source']; cy = e.get('crop_y', 300)
    TF, CF = 'Pretendard-Black.otf', 'Pretendard-SemiBold.otf'
    if e.get('lang') == 'ja':
        TF, CF = JA[0], '/System/Library/Fonts/ヒラギノ角ゴシック W5.ttc'   # 출처 줄은 W5(W9·W6은 OCR이 두 상자로 끊어 겹침 검사에 걸림)
        for k, v in STY.items(): v['font'] = JA[2]   # 자막은 전부 M PLUS Rounded: 히라기노 각고딕 ママ·ない를 ko-KR OCR이 한글(시지·농)로 읽어 hangul_fail에 걸림(12/10 실측)
    # 1) 컷 + 확대: 원본 초 → 완성본 초
    fc = ''; cuts = []; t = 0.0
    for i, g in enumerate(e['segments']):
        a, b = g['src']; z, zx, zy = (g.get('zoom') or [1, 540, 960]); sp = g.get('speed', 1)   # speed<1 슬로(반전 순간을 눈으로 보이게, 12/09 판정 '머리털 반전이 안 보임')
        cw, ch = 1080 / z, 1920 / z; x0 = min(max(zx - cw / 2, 0), 1080 - cw); y0 = min(max(zy - ch / 2, 0), 1920 - ch)
        zf = f'crop={cw:.0f}:{ch:.0f}:{x0:.0f}:{y0:.0f},scale=1080:1920,' if z != 1 else ''
        eqf = f"eq=gamma={g['gamma']}," if g.get('gamma') else ''   # 검은 털 결이 보이게 어두운 곳을 밝힘(12/09 판정 '머리털이 안 보임')
        cmp = g.get('compare'); L = (b - a) / sp
        if cmp:   # 위아래 비교: 지금 구간 + 다른 순간 한 장(정지), 칸마다 이름표(12/09 판정 2회 '머리털 서는 반전이 화면에서 안 보임')
            HH = VH // 2
            def half(head, zz, tag):
                z2, x2, y2 = zz; w2, h2 = 1080 / z2, HH / z2
                xa = min(max(x2 - w2 / 2, 0), 1080 - w2); ya = min(max(y2 - h2 / 2, 0), 1920 - h2)
                return f'{head},crop={w2:.0f}:{h2:.0f}:{xa:.0f}:{ya:.0f},scale=1080:{HH},{eqf}setsar=1,trim=duration={L:.3f}[{tag}{i}];'
            ts = cmp['still']
            fc += half(f'[0:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{sp},fps=30', g.get('zoom') or [1.6, 540, 900], 'm')
            fc += half(f'[0:v]trim={ts}:{ts + 0.05},setpts=PTS-STARTPTS,fps=30,tpad=stop_mode=clone:stop_duration={L + 1:.2f}', cmp['zoom'], 's')
            top, bot = ('m', 's') if cmp.get('main', 'top') == 'top' else ('s', 'm')
            lab = label_png(cmp['labels'], W, i)
            fc += f'[{top}{i}][{bot}{i}]vstack=inputs=2[st{i}];movie={lab}[lb{i}];[st{i}][lb{i}]overlay=0:0,setsar=1[v{i}];[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,atempo={sp}[a{i}];'
        else:
            fc += f'[0:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{sp},fps=30,{zf}crop=1080:{VH}:0:{cy},{eqf}setsar=1[v{i}];[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,atempo={sp}[a{i}];'
        cuts.append(round(t, 3)); t += (b - a) / sp
    n = len(e['segments']); total = round(t, 3)
    fc += ''.join(f'[v{i}][a{i}]' for i in range(n)) + f'concat=n={n}:v=1:a=1[v][a]'
    run('ffmpeg', '-y', '-v', 'error', '-i', src, '-filter_complex', fc, '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '14', '-c:a', 'pcm_s16le', '-ar', '48000', '-ac', '2', W + '/cut.mov')
    # 2) 내레이션(TTS)과 낱말 자막
    subs = [s for s in e.get('subs', []) if s.get('auto') != 'narr']
    tts = None
    if e.get('narr'):
        nn = e['narr']; tts = W + '/tts.mp3'
        first = min(s['t0'] for s in subs) if subs else 99
        sys.path.insert(0, REPO + '/scripts'); import voice_make
        vo = nn.get('voice', 'ko-KR-SunHiNeural'); cu = voice_make.is_custom(vo)
        # 12/12 사이트에서 고른 목소리(VOICEVOX·일레븐랩스 웹)는 낱말 시각을 안 준다 → 기본 목소리로 낱말 나눔·시각을 얻어 길이 비율로 맞춘다
        words = asyncio.run(_tts(nn['text'], (e.get('voice_before_user_pick') or voice_make.DEF.get(voice_make.lang(e), voice_make.DEF['en'])) if cu else vo, nn.get('rate', '+10%'), W + '/base.mp3' if cu else tts))
        if cu:
            raw = voice_make.prepare(vo, [nn['text']], nn.get('rate', '+10%'))[0]; cut = W + '/raw.wav'
            run('ffmpeg', '-y', '-v', 'error', '-i', str(raw), '-af', 'silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse', '-ar', '48000', cut)
            tempo = max(1.0, dur(cut) / max(.3, first - nn.get('at', 0)))   # 다음 자막 전에 말이 끝나게
            if tempo > 1.35: sys.exit(f'고른 목소리가 너무 길다: {dur(cut):.2f}초, 다음 자막 {first}초 — 문장을 줄이거나 다른 목소리를 고른다')
            run('ffmpeg', '-y', '-v', 'error', '-i', cut, '-af', f'atempo={tempo:.3f}', '-b:a', '192k', tts)
            a0, k = words[0][0], dur(cut) / tempo / (words[-1][1] - words[0][0])
            words = [((a - a0) * k, (b - a0) * k, w) for a, b, w in words]
        ns = narr_subs(nn, words, dur(tts))
        spoken = nn.get('at', 0) + words[-1][1]
        if spoken > first + .05:   # 참고: 내레이션 자막은 말 끝+0.2초까지 남는다. 말이 안 끝났는데 다음 자막이 뜨면 거부
            sys.exit(f'내레이션 말이 {spoken:.2f}초에 끝나는데 다음 자막이 {first}초에 뜸 — 문장을 줄이거나 rate를 올리거나 다음 자막을 늦춘다')
        if ns[-1]['t1'] > first + .05: ns[-1]['t1'] = first   # 다음 자막이 뜨면 내레이션 자막은 내려간다(빈틈·겹침 없이)
        e['subs'] = ns + subs; json.dump(e, open(ep, 'w'), ensure_ascii=False, indent=1)   # gate가 보는 자막 목록에 내레이션 조각도 남긴다
        subs = e['subs']
    # 3) 제목·출처 층
    lay = Image.new('RGBA', (1080, 1920), (0, 0, 0, 255)); d = ImageDraw.Draw(lay)
    tc = [tuple(c) for c in e.get('title_colors', [[255, 255, 255], [255, 222, 0]])]
    for i, ln in enumerate(e['title']):
        fs = 84
        while font(TF, fs).getlength(ln) > 1000 and fs > 50: fs -= 2
        d.text((540, 140 + i * 108), ln, font=font(TF, fs), fill=tc[i], anchor='mm', stroke_width=6, stroke_fill=(0, 0, 0))
    if e.get('lang') == 'ja' and ' ' in e['credit']:   # 일본 채널: "元動画:"만 히라기노, @계정·(Instagram)은 Pretendard(히라기노 밑줄에서 ko OCR이 상자를 끊어 워터마크·겹침 검사 오탐, 12/10 실측)
        ca, cb = e['credit'].split(' ', 1); ca += ' '; fa, fb = font(CF, 36), font('Pretendard-SemiBold.otf', 36)
        wa = d.textlength(ca, font=fa); x0 = 540 - (wa + d.textlength(cb, font=fb)) / 2
        d.text((x0, 346), ca, font=fa, fill=(215, 215, 215), anchor='lm'); d.text((x0 + wa, 346), cb, font=fb, fill=(215, 215, 215), anchor='lm')
    else:
        d.text((540, 346), e['credit'], font=font(CF, 36), fill=(215, 215, 215), anchor='mm')
    lay.save(W + '/layer.png')
    # 4) 영상 합성
    ins = ['-i', W + '/cut.mov', '-loop', '1', '-t', str(total), '-i', W + '/layer.png']
    g = '[1:v]format=rgba[bg];[bg][0:v]overlay=0:%d[b0]' % VY; last = 'b0'; k = 2
    for j, s in enumerate(subs):
        p = text_png(s, W); ins += ['-loop', '1', '-t', str(total), '-i', p]
        xs = "'12*sin(t*47)'" if s.get('shake') else '0'; ys = "'8*cos(t*53)'" if s.get('shake') else '0'   # 참고 4.6초 빨간 큰 글씨 떨림
        g += f";[{last}][{k}:v]overlay=x={xs}:y={ys}:enable='between(t,{s['t0']},{s['t1'] - 0.001})'[b{j + 1}]"; last = f'b{j + 1}'; k += 1
    # 5) 소리: 원본(내레이션 동안 줄임) + TTS = 말소리, 효과음은 그 순간 말소리 기준, 음악은 말소리보다 5dB 작게
    import mix_check, sfx_level
    run('ffmpeg', '-y', '-v', 'error', '-i', W + '/cut.mov', '-vn', '-ac', '1', '-ar', '48000', W + '/orig.wav')
    ratio = mix_check.own_music(W + '/orig.wav', total)
    dk = e.get('narr', {}).get('duck', .35); ne = (e['narr'].get('at', 0) + dur(tts) + .1) if tts else 0
    vf = f"dynaudnorm=f=250:g=5:m=10,volume='if(lt(t,{ne:.2f}),{dk},1)':eval=frame,loudnorm=I=-17:TP=-3"   # 원본 말·현장음 장면별 크기 먼저 고르게(gate 퍼짐 9dB)
    if tts:
        run('ffmpeg', '-y', '-v', 'error', '-i', W + '/orig.wav', '-i', tts, '-filter_complex',
            f"[0:a]{vf}[o];[1:a]aresample=48000,loudnorm=I=-17:TP=-3,adelay={int(e['narr'].get('at', 0) * 1000)}|{int(e['narr'].get('at', 0) * 1000)}[n];[o][n]amix=inputs=2:duration=first:normalize=0[s]",
            '-map', '[s]', '-ac', '1', W + '/speech.wav')
    else:
        run('ffmpeg', '-y', '-v', 'error', '-i', W + '/orig.wav', '-af', vf, W + '/speech.wav')
    bed = sfx_level.Bed(W + '/speech.wav'); sx = []; sfx_rec = []
    for s in e.get('sfx', []):
        f = s['file'] if os.path.isabs(s['file']) else f"{REPO}/{s['file']}"
        v, rec = sfx_level.vol_for(f, s['t'], bed); sx.append((f, s['t'], v)); sfx_rec.append(dict(t=s['t'], file=os.path.basename(f), **rec))
    bgm = e.get('bgm'); rec = None
    if bgm and ratio >= .5: bgm = None; rec = dict(bgm_off='원본 자체 배경 50% 이상')
    ai = ['-i', W + '/speech.wav']; mx = '[0:a]anull[sp]'; parts = ['[sp]']; q = 1
    for f, t0, v in sx:
        ai += ['-i', f]; mx += f';[{q}:a]aresample=48000,aformat=channel_layouts=mono,volume={v:.4f},adelay={int(t0 * 1000)}|{int(t0 * 1000)}[x{q}]'; parts.append(f'[x{q}]'); q += 1
    if bgm:
        bp = bgm if os.path.isabs(bgm) else f'{REPO}/{bgm}'
        run('ffmpeg', '-y', '-v', 'error', '-ss', str(e.get('bgm_ss', 0)), '-t', str(total), '-i', bp, '-ac', '1', '-ar', '48000', W + '/bgm.wav')
        gdb, rec = mix_check.fit(W + '/speech.wav', W + '/bgm.wav', total)
        ai += ['-i', W + '/bgm.wav']; mx += f';[{q}:a]volume={gdb:.2f}dB,afade=t=in:d=0.3,afade=t=out:st={total - .6:.2f}:d=0.6[bg]'; parts.append('[bg]'); q += 1
    fo = e.get('fade_out', .8)   # 끝 카드 뒤 현장음이 한창인 채 끊기지 않게(gate tail_fail)
    mx += ';' + ''.join(parts) + f'amix=inputs={len(parts)}:duration=first:normalize=0,afade=t=out:st={total - fo:.2f}:d={fo},alimiter=limit=0.8:level=false[mix]'
    run('ffmpeg', '-y', '-v', 'error', *ai, '-filter_complex', mx, '-map', '[mix]', '-ac', '2', '-ar', '48000', W + '/mix.wav')
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    run('ffmpeg', '-y', '-v', 'error', *ins, '-i', W + '/mix.wav', '-filter_complex', g, '-map', f'[{last}]', '-map', f'{k}:a', '-t', str(total),
        '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', '30', '-c:a', 'aac', '-b:a', '192k', out)
    import level_out
    lo, hi = level_out.spread(out)
    if hi - lo > 8: run('python3', f'{D}/level_out.py', out)   # make_short.py와 같이 장면별 크기 퍼짐 8dB 넘으면 맞춘다(qa 9dB)
    run('ffmpeg', '-y', '-v', 'error', '-i', out, '-c:v', 'copy', '-af', f'afade=t=out:st={total - fo:.2f}:d={fo}', '-c:a', 'aac', '-b:a', '192k', W + '/faded.mp4')
    os.replace(W + '/faded.mp4', out)   # level_out이 끝 페이드를 되살리므로 맨 마지막에 한 번 더(gate tail_fail)
    mix_check.write(out, dur(out), ratio, rec)
    json.dump(dict(cuts=cuts, sfx=sfx_rec, subs=subs, total=total), open(out + '.dub.json', 'w'), ensure_ascii=False, indent=1)
    print(out, total, 'cuts', cuts)


if __name__ == '__main__': main()
