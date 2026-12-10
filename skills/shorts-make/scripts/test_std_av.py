"""std_av·새 함수 시험(12/10 skillopt). 3초 합성 클립(ffmpeg lavfi)으로 필터 그래프를 실제로 돌려 숫자를 잰다.
쓰기: python3 test_std_av.py   → 끝에 '시험 전부 통과' 또는 실패 목록."""
import json, os, re, shutil, subprocess, sys, tempfile
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import std_av as S, req_checks as RQ
t = tempfile.mkdtemp(); bad = []
def case(n, got, want):
    ok = bool(got) == want; print('OK ' if ok else 'XX ', n, '→', got); ok or bad.append(n)
def ff(*a):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *[str(x) for x in a]], check=True)

# ---- 출력 형식(+faststart·yuv420p·BT.709·CFR) ----
good, plain = t + '/good.mp4', t + '/plain.mp4'
CSN = 'scale=out_color_matrix=bt709:out_range=tv,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709,format=yuv420p'
ff('-f', 'lavfi', '-i', 'testsrc2=s=1080x1920:r=30:d=3', '-f', 'lavfi', '-i', 'sine=f=440:d=3', '-vf', CSN, '-c:v', 'libx264', '-fps_mode', 'cfr', '-c:a', 'aac', '-movflags', '+faststart', good)
ff('-f', 'lavfi', '-i', 'testsrc2=s=1080x1920:r=30:d=3', '-c:v', 'libx264', '-pix_fmt', 'yuv444p', plain)
case('형식: faststart·yuv420p·bt709·CFR 맞는 파일 통과', S.output_check(good), False)
pb = S.output_check(plain)
case('형식: moov 뒤·yuv444p·태그 없음 잡음', len(pb) >= 3 and any('moov' in x for x in pb) and any('yuv420p' in x for x in pb), True)
untag = t + '/untag.mp4'
ff('-f', 'lavfi', '-i', 'testsrc2=s=320x240:r=30:d=2', '-f', 'lavfi', '-i', 'sine=f=440:d=2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', untag)
case('형식: 태그 없는 파일 잡음', bool(S.output_check(untag)), True)
fin = S.finalize(untag)
case(f'finalize: 2-pass 소리 + 태그 다시 붙임 + faststart → 문제 {S.output_check(untag)}', S.output_check(untag), False)
case('형식: atoms에서 moov가 mdat 앞', S.atoms(good).index('moov') < S.atoms(good).index('mdat'), True)

# ---- 2-pass loudnorm ----
quiet = t + '/quiet.mp4'
ff('-f', 'lavfi', '-i', 'testsrc2=s=320x240:r=30:d=6', '-f', 'lavfi', '-i', 'anoisesrc=c=pink:a=0.02:d=6', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', quiet)
b0 = S.ebur128(quiet)
rec = S.loudnorm_2pass(quiet, t + '/ln.mp4')
a0 = S.ebur128(t + '/ln.mp4')
case(f"2-pass: {b0['I']:.1f} → {a0['I']:.1f} LUFS(-14±1)", abs(a0['I'] + 14) <= 1.0, True)
case(f"2-pass: 트루피크 {a0['TP']:.1f} dBTP ≤ -1(gate 상한)", a0['TP'] <= -1.0, True)
case('2-pass: 영상은 다시 인코딩 안 함(-c:v copy, 프레임 수 같음)', subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v', '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', t + '/ln.mp4'], capture_output=True, text=True).stdout.strip() == '180', True)
loud = t + '/loud.wav'
ff('-f', 'lavfi', '-i', 'sine=f=1000:d=4', '-af', 'volume=0.99', loud)
r2 = S.loudnorm_2pass(loud, t + '/loud_ln.mp4')
case(f"2-pass: 큰 사인파 피크 {r2['after']['TP']:.1f} dBTP ≤ -1", r2['after']['TP'] <= -1.0, True)
# 12/10 nm22: 조용한 말 + 짧은 큰 소리(피크 여유 없음) → 리미터 없이는 dynamic으로 빠져 -16 LUFS에서 멈춤
# (measured_LRA 0.00이면 ffmpeg 9.1 loudnorm은 linear를 안 한다 → 시험 소리는 크기가 출렁이게 만든다)
spk = t + '/spiky.wav'
ff('-f', 'lavfi', '-i', "aevalsrc='0.05*(1+0.6*sin(2*PI*0.2*t))*sin(2*PI*440*t)+0.9*lt(mod(n,48000),24)':s=48000:d=10", spk)
r3 = S.loudnorm_2pass(spk, t + '/spiky_ln.mp4')
case(f"2-pass: 큰 피크 섞인 조용한 소리도 {r3['after']['I']:.1f} LUFS(-14±1)", abs(r3['after']['I'] + 14) <= 1.0, True)
case(f"2-pass: 그때 리미터 먼저·linear 유지(linear={r3['linear']})", r3['limiter'] and r3['linear'], True)
case(f"2-pass: 그때도 피크 {r3['after']['TP']:.1f} dBTP ≤ -1", r3['after']['TP'] <= -1.0, True)

# ---- 사이드체인 더킹: 말 나오는 동안 배경음악이 몇 dB 내려가나 ----
vo, mu, out = t + '/voice.wav', t + '/music.wav', t + '/duck.wav'
ff('-f', 'lavfi', '-i', 'sine=f=300:d=3', '-af', "volume='if(between(t,1,2),2,0)':eval=frame", vo)   # 1~2초만 말, RMS 약 -15dBFS(보통 말소리; sine 기본 진폭 1/8)
ff('-f', 'lavfi', '-i', 'sine=f=2000:d=3', '-af', 'volume=0.6', mu)   # 배경음악 약 -25dBFS
ff('-i', mu, '-i', vo, '-filter_complex', S.sidechain_graph('[0:a]', '[1:a]', '[o]'), '-map', '[o]', out)
lv = lambda a, b: RQ.vocal_rms(out, a, b)
gap = lv(0.2, 0.9) - lv(1.3, 1.9)
case(f'사이드체인: 말 나오는 칸 음악 {gap:.1f}dB 내려감(≥6)', gap >= 6, True)
case(f'사이드체인: 말 없는 칸은 원래 크기(차 {abs(lv(0.2, 0.9) - RQ.vocal_rms(mu, 0.2, 0.9)):.2f}dB ≤ 0.5)', abs(lv(0.2, 0.9) - RQ.vocal_rms(mu, 0.2, 0.9)) <= 0.5, True)

# ---- 흐림 채움(blur pad) 크기 ----
sys.path.insert(0, '/Users/ram/programming/vibecoding/쇼츠')
import make_short as MS
src169 = t + '/wide.mp4'
ff('-f', 'lavfi', '-i', 'nullsrc=s=1920x1080:r=30:d=1', '-vf', 'geq=lum=random(1)*255:cb=128:cr=128,format=yuv420p', '-c:v', 'libx264', '-crf', '10', src169)   # 잔무늬(흐리면 티 남)
vf = MS.blur_pad_vf({'wide': 1.0}, {'title': ['a']}, 1920, 1080)
bp = t + '/bp.mp4'
ff('-i', src169, '-filter_complex', '[0:v]' + vf + '[v]', '-map', '[v]', '-frames:v', '10', bp)
wh = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', bp], capture_output=True, text=True).stdout.strip()
case(f'흐림 채움: 결과 크기 {wh}', wh == '1080,1920', True)
ff('-i', bp, '-frames:v', '1', t + '/bp.png')
from PIL import Image, ImageFilter
import numpy as np
im = np.asarray(Image.open(t + '/bp.png').convert('L')).astype(float)
fg_h = round(1080 * 1080 / 1920)   # 원본 폭 그대로 = 높이 608
top = (1920 - fg_h) // 2   # overlay y=(H-h)/2-TOP 뒤 pad TOP → 화면 한가운데
edge = lambda a: float(np.abs(np.diff(a, axis=1)).mean())
case(f'흐림 채움: 가운데 원본은 또렷(가장자리 세기 {edge(im[top + 50:top + fg_h - 50]):.1f})', edge(im[top + 50:top + fg_h - 50]) > 5 * edge(im[MS.TOP + 20:top - 20]), True)
case(f'흐림 채움: 위 빈칸이 검정이 아니라 흐린 화면(평균 밝기 {im[MS.TOP + 20:top - 20].mean():.0f})', im[MS.TOP + 20:top - 20].mean() > 15, True)
case(f'흐림 채움: 원본 높이 그대로 {fg_h}px(양옆 안 자름 = 폭 1920→1080 비율 유지)', edge(im[top + 5:top + 15]) > 5 * edge(im[top - 30:top - 10]) and edge(im[top + fg_h - 15:top + fg_h - 5]) > 5 * edge(im[top + fg_h + 10:top + fg_h + 30]), True)
case('흐림 채움: 맨 위 제목 띠는 검정 그대로', im[:MS.TOP - 10].mean() < 5, True)

# ---- 짧은 컷 늘리기·합치기 ----
e = {'source': 'x.mp4', 'segments': [{'src': [0, 3]}, {'src': [10, 11.2]}, {'src': [20, 24]}]}
e2, log = S.fix_short_segments(json.loads(json.dumps(e)), src_dur=60)
case(f'짧은 컷: 1.2초 → {e2["segments"][1]["src"]}', (e2['segments'][1]['src'][1] - e2['segments'][1]['src'][0]) >= 2.0, True)
case('짧은 컷: 다른 컷은 안 건드림', e2['segments'][0]['src'] == [0, 3] and e2['segments'][2]['src'] == [20, 24], True)
e = {'source': 'x.mp4', 'segments': [{'src': [10, 11]}, {'src': [11, 15]}]}
e2, log = S.fix_short_segments(e, src_dur=60)
case(f'짧은 컷: 바로 이어진 다음 컷과 합침 → {[s["src"] for s in e2["segments"]]}', len(e2['segments']) == 1 and e2['segments'][0]['src'] == [10, 15], True)
e = {'source': 'x.mp4', 'segments': [{'src': [10, 11.5]}, {'src': [11.8, 15], 'rank': 2}]}
e2, _ = S.fix_short_segments(e, src_dur=60)
case(f'짧은 컷: 다음 컷과 겹치지 않게 앞으로 늘림 → {e2["segments"][0]["src"]}', e2['segments'][0]['src'][1] <= 11.8 and e2['segments'][0]['src'][1] - e2['segments'][0]['src'][0] >= 2.0, True)
e = {'source': 'x.mp4', 'segments': [{'src': [0, 0.27], 'flash': 0.27}, {'src': [1, 1.6], 'freeze': True}, {'src': [2, 3.2], 'card': True}]}
e2, log = S.fix_short_segments(json.loads(json.dumps(e)), src_dur=60)
case('짧은 컷: 번쩍·정지·카드는 안 건드림(BREAK_LEN 기준)', e2 == e and not log, True)
e = {'source': 'x.mp4', 'segments': [{'src': [10, 11.4]}]}
e2, _ = S.fix_short_segments(e, src_dur=60, bounds=[11.6])
case(f'짧은 컷: 장면 경계(11.6) 넘어 다음 장면이 새지 않음 → {e2["segments"][0]["src"]}', e2['segments'][0]['src'][1] <= 11.6 and e2['segments'][0]['src'][1] - e2['segments'][0]['src'][0] >= 2.0, True)
e = {'segs': [{'a': 5, 'b': 6}], 'src': 'x.mp4'}
e2, _ = S.fix_short_segments(e, src_dur=60)
case(f'짧은 컷: segs a·b 형식(nm) → {e2["segs"][0]}', e2['segs'][0]['b'] - e2['segs'][0]['a'] >= 2.0, True)
e = {'segments': [{'type': 'draw', 'dur': 1.6, 'img': 'a.png'}]}
e2, _ = S.fix_short_segments(e)
case(f'짧은 컷: 그림 1.6초 → {e2["segments"][0]["dur"]}', e2['segments'][0]['dur'] >= 2.0, True)
case('짧은 컷: 고친 편은 seg_min_fail 통과', RQ.seg_min_fail(S.fix_short_segments({'source': 'x', 'segments': [{'src': [0, 1]}, {'src': [5, 6.5]}]}, src_dur=60)[0]), False)

# ---- 장면 경계(PySceneDetect AdaptiveDetector·scdet) ----
cut = t + '/cut.mp4'
ff('-f', 'lavfi', '-i', 'color=c=red:s=320x240:r=30:d=1.5', '-f', 'lavfi', '-i', 'testsrc2=s=320x240:r=30:d=1.5', '-filter_complex', '[0:v][1:v]concat=n=2:v=1[v]', '-map', '[v]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', cut)
sc = S.scdet(cut)
case(f'scdet: 1.5초 장면 바뀜 찾음 {sc}', any(abs(x - 1.5) < 0.1 for x in sc), True)
psd = S.scene_bounds(cut, 0, 3)
_src_es = open(S.__file__).read()
case('ensure_segments: 짧은 컷 근처 원본 장면 경계를 fix_short_segments에 넘김(12/10 husky 0.5초 조각)', 'fix_short_segments(e, sd, bounds)' in _src_es and 'scene_bounds(full, a, b)' in _src_es, True)
case(f'PySceneDetect: 1.5초 경계 {psd}', any(abs(x - 1.5) < 0.1 for x in psd), True)
sh = S.shots(cut)
case(f'shots: 컷 {sh["n"]}개·최단 {sh["min"]}초·2초 미만 {sh["under2"]}개', sh['n'] == 2 and sh['under2'] == 2, True)

# ---- 끝 말 잘림(35): 목소리 칸 합성 ----
src = t + '/talk.mp4'
ff('-f', 'lavfi', '-i', 'testsrc2=s=320x240:r=30:d=10', '-f', 'lavfi', '-i', 'sine=f=200:d=10', '-af', "volume='if(between(t,3,6.2),0.6,0)':eval=frame", '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-shortest', src)
os.makedirs(src + '.sep/htdemucs/src', exist_ok=True)
ff('-i', src, '-vn', src + '.sep/htdemucs/src/vocals.wav')
ep = {'source': src, 'segments': [{'src': [1, 5.0]}]}
case('끝 말 잘림: 말 한가운데(5.0초, 말은 6.2초까지) 막힘', RQ.end_cut_fail(ep), True)
case('끝 말 잘림: 말 끝난 뒤(6.5초) 통과', RQ.end_cut_fail({'source': src, 'segments': [{'src': [1, 6.5]}]}), False)
msg = S.extend_end_to_silence(ep)
case(f'끝 말 잘림: 목소리 멎는 곳까지 늘림 → {ep["segments"][0]["src"]} ({msg})', 6.2 <= ep['segments'][0]['src'][1] <= 6.6, True)
case('끝 말 잘림: 늘린 뒤 검사 통과', RQ.end_cut_fail(ep), False)
case('끝 말 잘림: 원본 소리 끈 끝 컷은 안 봄', RQ.end_cut_fail({'source': src, 'segments': [{'src': [1, 5.0], 'orig_vol': 0}]}), False)

# ---- 측정 묶음 ----
m = S.measure(good)
case(f'measure: 키 전부 {sorted(m)}', all(k in m for k in ('lufs', 'tp', 'n', 'min', 'under2', 'black_s', 'freeze_s', 'silence_s', 'format')), True)
blk = t + '/blk.mp4'
ff('-f', 'lavfi', '-i', 'color=c=black:s=320x240:r=30:d=1', '-f', 'lavfi', '-i', 'testsrc2=s=320x240:r=30:d=2', '-filter_complex', '[0:v][1:v]concat=n=2:v=1[v]', '-map', '[v]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', blk)
case(f'blackdetect: 검은 화면 {S.detect(blk, "black")}초', 0.9 <= S.detect(blk, 'black') <= 1.1, True)
fz = t + '/fz.mp4'
ff('-f', 'lavfi', '-i', 'color=c=gray:s=320x240:r=30:d=4', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', fz)
case(f'freezedetect: 멈춘 화면 {S.detect(fz, "freeze")}초', S.detect(fz, 'freeze') >= 3.5, True)
sil = t + '/sil.wav'
ff('-f', 'lavfi', '-i', 'sine=f=440:d=3', '-af', "volume='if(between(t,1,2),0,1)':eval=frame", sil)
case(f'silencedetect: 조용한 칸 {S.detect(sil, "silence")}초', 0.4 <= S.detect(sil, 'silence') <= 1.1, True)
sim = S.similarity(good, good)
case(f'SSIM·VMAF: 같은 영상 {sim}', (sim['ssim'] or 0) > 0.99 and (sim['vmaf'] is None or sim['vmaf'] > 90), True)

# ---- sub_face Vision 머리(옆얼굴) 읽기 ----
import importlib.util as _iu
src_sf = open(D + '/sub_face.py').read()
case('sub_face: Vision 얼굴·자세 머리를 더함', 'vision_heads(' in src_sf and "'hpose'" in src_sf, True)
def _pick(fs, top):   # sub_face는 opencv 4.x 때문에 uv로 다시 실행되므로 명령으로 부른다
    return json.loads(subprocess.run(['python3', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sub_face.py'), 'pick', json.dumps(fs), str(top)], capture_output=True, text=True).stdout.strip().splitlines()[-1])
_p = _pick([[300, 950, 700, 1200]], 400)   # 12/10 bp-roast: 얼굴 y 950~1200 → 턱 아래는 UI 자리라 얼굴 위로
case(f"sub_face fix: 얼굴 아래가 UI 자리면 얼굴 위로(y {_p['y']})", _p['y'] + _p['half'] <= _p['ui'] and _p['y'] + _p['half'] <= 950, True)
_p2 = _pick([[300, 500, 700, 800]], 400)
case(f"sub_face fix: 턱 아래 자리 있으면 턱 아래(y {_p2['y']})", _p2['y'] - _p2['half'] >= 800 and _p2['y'] + _p2['half'] <= _p2['ui'], True)
case('people_frame: 춤·아이돌 편 기본 view 1.0', "cfg['view'] = 1.0" in open(D + '/people_frame.py').read(), True)
case('make_short: 한 번짜리 loudnorm 없음·finalize 부름', 'loudnorm=I=-14:TP=-2' not in open('/Users/ram/programming/vibecoding/쇼츠/make_short.py').read() and 'std_av.finalize(out)' in open('/Users/ram/programming/vibecoding/쇼츠/make_short.py').read(), True)
case('make_short: 렌더 전 짧은 컷 정리', 'std_av\').ensure_segments(cfg_path)' in open('/Users/ram/programming/vibecoding/쇼츠/make_short.py').read(), True)
shutil.rmtree(t, ignore_errors=True)
print('시험', '실패: ' + ', '.join(bad) if bad else '전부 통과'); sys.exit(bool(bad))
