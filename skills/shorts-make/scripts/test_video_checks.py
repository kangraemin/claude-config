"""영상 검사 합성 시험(12/10 skillopt) — 실제 영상이 없는 지적(13·19·22·24·26·28·29·30·31·32·33·14·20)을 lavfi로 만든 영상으로 실패·통과 한 쌍씩.
돌리기: python3 test_video_checks.py  → 마지막 줄 "시험 전부 통과"."""
import os, sys, json, subprocess, tempfile, time
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import req_checks as RQ, gate, source_music as SM
T = tempfile.mkdtemp(prefix='tvc_')
FONT = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
fails = []; n = 0
def ok(name, cond, info=''):
    global n; n += 1
    print(('OK   ' if cond else 'FAIL ') + name + ('' if cond else f'  → {info}'))
    if not cond: fails.append(name)
def ff(*a):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-400:])
def dt(text, x, y, size=64):
    return ('t', text, x, y, size)
def box(x, y, w, h):
    return ('b', x, y, w, h)
def layer(items, p):
    """글자·띠를 투명 PNG 한 장에(PIL, 흰 글씨+검정 테두리). x가 'c'면 가운데."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGBA', (1080, 1920), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
    for it in items:
        if it[0] == 'b': _, x, y, w, h = it; g.rectangle([x, y, x + w, y + h], fill=(0, 0, 0, 255)); continue
        _, s, x, y, size = it; f = ImageFont.truetype(FONT, size)
        if x == 'c': x = (1080 - g.textlength(s, font=f)) / 2
        g.text((x, y), s, font=f, fill='white', stroke_width=5, stroke_fill='black')
    im.save(p)
def vid(name, *items, dur=6, top=400, bot=1920, audio='anullsrc=r=48000:cl=stereo', base='gray'):
    """검은 1080x1920 위 top~bot 칸에 움직이는 노이즈 영상(영상 칸), 그 위에 글자·띠 PNG."""
    p = f'{T}/{name}.mp4'; png = f'{T}/{name}.png'
    layer([i for it in items for i in (it if isinstance(it, list) else [it])], png)
    h = bot - top
    fc = f"color=black:s=1080x1920:r=30:d={dur}[bg];color={base}:s=135x{h // 8}:r=30:d={dur},noise=alls=35:allf=t,scale=1080:{h}:flags=neighbor[mv];[bg][mv]overlay=0:{top}[b0];[b0][2:v]overlay=0:0,format=yuv420p[v]"
    ff('-f', 'lavfi', '-t', str(dur), '-i', 'nullsrc', '-f', 'lavfi', '-t', str(dur), '-i', audio, '-loop', '1', '-t', str(dur), '-i', png,
       '-filter_complex', fc, '-map', '[v]', '-map', '1:a', '-c:v', 'libx264', '-preset', 'ultrafast', '-c:a', 'aac', '-t', str(dur), p)
    return p
def cues(p, **k):
    c = dict(total=RQ.dur(p)); c.update(k); json.dump(c, open(p[:-4] + '.cues.json', 'w'))

# ---- 31 cm6 "배경음악고도뭔가 깨져서들림": 꽉 찬(클리핑) 소리 ----
a = vid('clip', audio='sine=f=220:r=48000,volume=30')
b = vid('clean', audio='sine=f=220:r=48000,volume=0.5')
ok('31 broken_audio: 클리핑 소리 실패', bool(RQ.broken_audio_fail(a, {})), RQ.broken_audio_fail(a, {}))
ok('31 broken_audio: 깨끗한 소리 통과', RQ.broken_audio_fail(b, {}) is None, RQ.broken_audio_fail(b, {}))

# ---- 14·20 jp20 "끝까지안나오자나", "또 끝에끊겨": 소리 한가운데서 끊김 ----
a = vid('abrupt', audio='sine=f=300:r=48000,volume=2')
b = vid('fade', audio='sine=f=300:r=48000,volume=2,afade=t=out:st=4.6:d=1.2')
ok('14·20 abrupt_end: 소리 한창일 때 끝 실패', bool(RQ.abrupt_end_fail(a, {})), RQ.abrupt_end_fail(a, {}))
ok('14·20 abrupt_end: 소리가 내려가서 끝 통과', RQ.abrupt_end_fail(b, {}) is None, RQ.abrupt_end_fail(b, {}))
x = (np.sin(np.arange(8000 * 8) / 8000 * 2 * np.pi * 220) * 8000)
ok('14·20 tail_cut: 곡 한창 끝 실패', bool(gate.tail_cut_fail(x)))
y = x.copy(); y[-8000 * 2:] *= np.linspace(1, 0, 16000) ** 3
ok('14·20 tail_cut: 곡 내려감 통과', gate.tail_cut_fail(y) is None, gate.tail_cut_fail(y))

# ---- 29·32 "밑에 자막 위치 좀 더 올려 유튜브에서 가리잖아", "자막위치 올리라고": 아래 UI 자리 ----
EP = {'subs': [[0, 6, 'WAIT FOR IT NOW']]}
a = vid('ui_low', dt('WAIT FOR IT NOW', 'c', 1650))
b = vid('ui_ok', dt('WAIT FOR IT NOW', 'c', 1000))
ok('29·32 ui_zone: 아래 672px 안 자막 실패', bool(gate.ui_zone_fail(a, EP)), gate.ui_zone_fail(a, EP))
ok('29·32 ui_zone: 1248px 위 자막 통과', gate.ui_zone_fail(b, EP) is None, gate.ui_zone_fail(b, EP))

# ---- 11 mb22 "원본 텍스트를 위에두라고", 7·30 "바뀔때마다 출처텍스트 바뀌게해" ----
E1 = {'credit': 'Source: @alphacat', 'segments': [{'src': [0, 6], 'credit': 'Source: @alphacat'}]}
a = vid('cr_low', dt('Source: @alphacat', 40, 880, 44))
b = vid('cr_top', dt('Source: @alphacat', 40, 440, 44))
ok('11 credit_screen: 출처 줄이 아래 실패', bool(RQ.credit_screen_fail(a, E1, 'mb22-x')), RQ.credit_screen_fail(a, E1, 'mb22-x'))
ok('11 credit_screen: 출처 줄 제목 밑 통과', RQ.credit_screen_fail(b, E1, 'mb22-x') is None, RQ.credit_screen_fail(b, E1, 'mb22-x'))
E2 = {'credit': 'x', 'segments': [{'src': [0, 3], 'credit': 'Source: @alphacat', 'source': 'a.mp4'}, {'src': [0, 3], 'credit': 'Source: @betadog', 'source': 'b.mp4'}]}
a = vid('cr_same', dt('Source: @alphacat', 40, 440, 44))
ok('7·30 credit_screen: 원본 2개인데 출처 한 줄 고정 실패', bool(RQ.credit_screen_fail(a, E2, 'tw21-x')), RQ.credit_screen_fail(a, E2, 'tw21-x'))
p1 = vid('c1', dt('Source: @alphacat', 40, 440, 44), dur=3); p2 = vid('c2', dt('Source: @betadog', 40, 440, 44), dur=3, base='0x303030')
b = f'{T}/cr_switch.mp4'
ff('-i', p1, '-i', p2, '-filter_complex', '[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]', '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'ultrafast', b)
ok('7·30 credit_screen: 클립 바뀔 때 출처도 바뀜 통과', RQ.credit_screen_fail(b, E2, 'tw21-x') is None, RQ.credit_screen_fail(b, E2, 'tw21-x'))

# ---- 22·24·26·33 순위 목록 왼쪽 위, 영상 칸 70% ----
ER = {'title': 'TOP 3 test', 'rank': {'labels': ['Alpha One', 'Beta Two', 'Gamma Three']}, 'segments': [{'rank': 3}, {'rank': 2}, {'rank': 1}]}
lab = lambda x, y: [dt(t, x, y + i * 90, 56) for i, t in enumerate(['3 Alpha One', '2 Beta Two', '1 Gamma Three'])]
a = vid('rk_br', lab(620, 1450))
b = vid('rk_tl', lab(40, 460))
c = vid('rk_half', lab(40, 800), top=760, bot=1560)
ok('22·33 rank_overlay: 목록 오른쪽 아래 실패', bool(RQ.rank_overlay_fail(a, ER)), RQ.rank_overlay_fail(a, ER))
ok('22·33 rank_overlay: 목록 영상 위 왼쪽 위 통과', RQ.rank_overlay_fail(b, ER) is None, RQ.rank_overlay_fail(b, ER))
# 12/11 순위 70% 한 줄은 장면 종류별 실패선으로 옮겼다(scene_height_fail). 42% 말 장면은 그 선에 걸린다
ok('24 scene_height: 영상이 화면 반(42%) 말 장면 실패', bool(RQ.scene_line_fail([(0, 'talk', .42, 0, 5)])), RQ.scene_line_fail([(0, 'talk', .42, 0, 5)]))
d = vid('rk_band', lab(40, 120))
ok('26 rank_overlay: 목록이 영상 밖 제목 띠 실패', bool(RQ.rank_overlay_fail(d, ER)), RQ.rank_overlay_fail(d, ER))

# ---- 19 tw20 "첨에 5위가 자막이안보임": 렌더 기록 자막이 화면에 안 읽힘 ----
a = vid('sv_miss')
cues(a, subs=[{'a': 0, 'b': 3, 'text': 'RANK FIVE'}])
b = vid('sv_ok', dt('RANK FIVE', 'c', 900))
cues(b, subs=[{'a': 0, 'b': 3, 'text': 'RANK FIVE'}])
ok('19 sub_visible: 자막 안 보임 실패', bool(RQ.sub_visible_fail(a, {})), RQ.sub_visible_fail(a, {}))
ok('19 sub_visible: 자막 읽힘 통과', RQ.sub_visible_fail(b, {}) is None, RQ.sub_visible_fail(b, {}))

# ---- 13 tw20 "브금이랑 존나 겹치는 부분이있어": 원본 음악 칸 위 우리 배경음악 ----
src = f'{T}/src_music.mp4'; ff('-f', 'lavfi', '-i', 'testsrc2=s=320x240:d=10', '-f', 'lavfi', '-i', 'sine=f=440:d=10', '-c:v', 'libx264', '-preset', 'ultrafast', '-shortest', src)
mask = [0] * 6 + [1] * 8 + [0] * 6       # 원본 3~7초가 음악(0.5초 칸)
cache = src + f'.music{SM.DB_MIN}bed{SM.BED_DB}.json'; json.dump(mask, open(cache, 'w')); os.utime(cache, (time.time() + 5, time.time() + 5))
EM = {'bgm': 'x.mp3', 'segments': [{'src': [0, 10], 'source': src}]}
a = vid('mo_on', dur=10); cues(a, has_bgm=True, cuts=[], bgm_off_spans=[])
b = vid('mo_off', dur=10); cues(b, has_bgm=True, cuts=[], bgm_off_spans=[[2.8, 7.2]])
ok('13 music_overlap: 원본 음악 4초 위 배경음악 실패', bool(RQ.music_overlap_fail(a, EM)), RQ.music_overlap_fail(a, EM))
ok('13 music_overlap: 그 칸 bgm_off 통과', RQ.music_overlap_fail(b, EM) is None, RQ.music_overlap_fail(b, EM))
EM0 = dict(EM, segments=[{'src': [0, 10], 'source': src, 'orig_vol': 0}])
ok('13 music_overlap: 원본 소리 끈 구간 통과', RQ.music_overlap_fail(a, EM0) is None, RQ.music_overlap_fail(a, EM0))
# 12/10 cues.json 없는 옛 렌더도 편 JSON으로 컷 시각·자동 끄기를 다시 계산해 본다(전엔 '확인 안 함'으로 넘어감)
c = vid('mo_nocues', dur=10)
ok('13 music_overlap: cues 없는 옛 렌더도 실패', bool(RQ.music_overlap_fail(c, EM)), RQ.music_overlap_fail(c, EM))
EMoff = dict(EM, segments=[{'src': [0, 10], 'source': src, 'bgm_off': True}])
ok('13 music_overlap: cues 없어도 구간 bgm_off면 통과', RQ.music_overlap_fail(c, EMoff) is None, RQ.music_overlap_fail(c, EMoff))

# ---- 28 cm-refmorgan "자막으로 왜 화면 대부분을가리지": 화면 띠 ----
a = vid('bx_band', box(0, 700, 1080, 700), dt('BIG BAND CAPTION', 60, 1000))
b = vid('bx_text', dt('SMALL CAPTION', 'c', 1000))
ok('28 box_cover: 영상 칸 큰 띠 실패', bool(gate.box_cover_fail(a)), gate.box_cover_fail(a))
ok('28 box_cover: 글자만 통과', gate.box_cover_fail(b) is None, gate.box_cover_fail(b))

print(f'\n{n}개 중 실패 {len(fails)}' if fails else f'\n{n}개 시험 전부 통과')
sys.exit(1 if fails else 0)
