"""gate.py 시험: 일부러 틀린 예는 막히고 맞는 예는 통과해야 한다. 쓰기: test_gate.py"""
import json, os, subprocess, sys, tempfile
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import gate, mix_check
t = tempfile.mkdtemp(); bad = []
gate.LEDGER = t + '/ledger.jsonl'   # 시험이 실제 판정 장부(~/.cache)를 건드리지 않게
def case(n, got, want):
    ok = bool(got) == want; print('OK ' if ok else 'XX ', n, '→', got or '통과'); ok or bad.append(n)
E = lambda *x: {'title': ['A', 'B'], 'subs': [dict(a=i, b=i + 1, text=s) for i, s in enumerate(x)]}
case('직업 제목 근거 없음', gate.identity_fail({'title': ['Actress Ha Ji-won', 'x']}), True)
case('직업 제목 일본어 근거 없음', gate.identity_fail({'title': ['女優ハ・ジウォンが']}), True)
case('직업 제목 근거 있음', gate.identity_fail({'title': ['Actress X'], 'identity_note': '태그 #배우'}), False)
case('직업 없는 제목', gate.identity_fail({'title': ['Cheerleader Ha Ji-won']}), False)
case('영어 채널 한글 자막', gate.lang_fail(E('안녕'), 'en'), True)
case('영어 채널 구간 안 한글 자막', gate.lang_fail({'title': ['A'], 'segments': [{'subs': [[0, 1, '안녕']]}]}, 'en'), True)
case('영어 채널 영어 자막', gate.lang_fail(E('hi'), 'en'), False)
case('한국어 채널 영어 자막', gate.lang_fail(E('hi', 'yo'), 'ko'), True)
# 12/12 Hola Perrito! 스페인어 채널: 틀린 예는 막히고 스페인어만 통과
case('스페인어 채널 한글 자막', gate.lang_fail(E('¡Mira esto!', '안녕'), 'es'), True)
case('스페인어 채널 일본어 자막', gate.lang_fail(E('¡Mira esto!', 'かわいい'), 'es'), True)
case('스페인어 채널 영어 자막', gate.lang_fail(E('¡Mira esto!', 'When your dog is funny'), 'es'), True)
case('스페인어 채널 스페인어 절반 안 됨', gate.lang_fail(E('TOP 5', 'OK', 'jaja'), 'es'), True)
case('스페인어 채널 스페인어 자막', gate.lang_fail(E('¡Mira lo que hizo!', 'El perrito no quiere bañarse', 'Guau'), 'es'), False)
case('hp 앞머리는 스페인어 채널', gate.channel('hp1-blind-dog') == ('Hola Perrito!', 'es') and gate.channel('animales-x') == ('Hola Perrito!', 'es'), True)
case('자막 겹침', gate.overlap_fail({'subs': [dict(a=0, b=2, text='x'), dict(a=1, b=3, text='y')]}), True)
case('자막 안 겹침', gate.overlap_fail(E('x', 'y')), False)
# 12/05 애니 성별 편: 30초 오카 치나미·16.2초 칸자키 히데리 정답 화면이 컷에서 빠짐
M = lambda ms, *src: {'must_show': ms, 'segments': [{'src': list(x)} for x in src]}
case('정답 화면 목록 없음', gate.must_show_fail({'segments': [{'src': [0, 5]}]}), True)
case('정답 화면 빠짐(29.6~30.9)', gate.must_show_fail(M([[29.6, 30.9, '오카 치나미 정답']], (25.7, 29.5), (30.9, 33.6))), True)
case('정답 화면 들어감', gate.must_show_fail(M([[29.6, 30.9, '오카 치나미 정답']], (25.7, 29.5), (29.6, 30.9))), False)
case('목록 비었는데 이유 없음', gate.must_show_fail(M([], (0, 5))), True)
# 12/07 ITZY 채령: 참고 54초가 원본 세 곳을 이었는데 가운데 대사 조각만 씀. 산이: 열차 뒷부분(결말) 빠짐
H = lambda *p: [(float(t), float(st), .5) for t, st in p]
import moments, tempfile as _tf
_d = _tf.mkdtemp(); moments.MOM, moments.SCAN = _d + '/m.csv', _d + '/s.csv'
from pathlib import Path as _P; moments.MOM, moments.SCAN = _P(moments.MOM), _P(moments.SCAN)
_ep = {'source_urls': {'video': 'https://www.youtube.com/watch?v=y7zlv89F78w'}}
case('순간 기록 없음', bool(gate.moments_fail(_ep)), True)
moments.save(moments.SCAN, moments.SC, [dict(vid='y7zlv89F78w', url='u', dur=1270, scanned_to=420, seen='')])
case('원본 앞부분만 훑음', bool(gate.moments_fail(_ep)), True)
moments.save(moments.SCAN, moments.SC, [dict(vid='y7zlv89F78w', url='u', dur=1270, scanned_to=1270, seen='')])
moments.save(moments.MOM, moments.MC, [dict(vid='y7zlv89F78w', url='u', a=i * 60, b=i * 60 + 8, what='라운드 장면 설명', why='반전', kind='', who='', used_in='', seen='') for i in range(2)])
case('21분 원본에 순간 2개뿐', bool(gate.moments_fail(_ep)), True)
moments.save(moments.MOM, moments.MC, [dict(vid='y7zlv89F78w', url='u', a=i * 60, b=i * 60 + 8, what='라운드 장면 설명', why='반전', kind='', who='', used_in='', seen='') for i in range(6)])
case('끝까지 훑고 순간 6개', gate.moments_fail(_ep), False)
case('틱톡 편은 대상 아님', gate.moments_fail({'source_urls': {'video': 'https://www.tiktok.com/@a/video/123'}}), False)
_r = {'source_urls': {'video': 'https://www.youtube.com/watch?v=y7zlv89F78w', 'reference': 'https://youtube.com/shorts/sG609pxAr_4'}}
case('참고 쇼츠를 원본으로 씀', bool(moments.check_fail({'source_urls': {'video': 'https://youtube.com/shorts/sG609pxAr_4', 'reference': 'https://youtube.com/shorts/sG609pxAr_4'}})), True)
case('참고 구간 분석 기록 없음', bool(moments.check_fail(_r)), True)
_rows = moments.load(moments.MOM, moments.MC); _rows.append(dict(vid='y7zlv89F78w', url='u', a=245, b=298, what='나는 있지가 싫다 라운드', why='혼자 O 들고 들켜서 남 탓', kind='', who='', used_in='', seen='', ref='sG609pxAr_4')); moments.save(moments.MOM, moments.MC, _rows)
case('참고 구간 분석 기록 있음', moments.check_fail(_r), False)
case('기승전결 없음', bool(gate.arc_fail(_r)), True)
case('기승전결 순서 틀림', bool(gate.arc_fail(dict(_r, arc={'기': [0, 5, '질문 깔기'], '승': [5, 12, '판 들기 긴장'], '전': [3, 8, '혼자 O 공개'], '결': [20, 30, '남 탓 마무리']}))), True)
case('기승전결 있음', gate.arc_fail(dict(_r, arc={'기': [0, 5, '질문 깔기'], '승': [5, 12, '판 들기 긴장'], '전': [12, 20, '혼자 O 공개'], '결': [20, 30, '남 탓 마무리']})), False)
case('참고 파일 없음', gate.ref_cover_fail({'source_urls': {'reference': 'u'}, 'segments': [{'src': [0, 5]}]}), True)
itzy = H(*[(t, 374 + t) for t in range(8)], *[(t, 237 + t) for t in range(8, 36)], *[(t, 352 + t) for t in range(36, 54)])
r, miss, tail = gate.ref_cover(itzy, [(245.3, 247.6), (254, 256.2), (257, 258.1), (263.7, 265.3), (270.5, 273.9), (273.9, 275.1), (287.5, 289.3), (293.9, 297.9)])
case('참고 세 곳 중 조각만(채령)', r < gate.REF_COVER, True)
case('참고 세 곳 다 씀', gate.ref_cover(itzy, [(374, 382), (245, 273), (273, 299), (388, 406)])[0] >= gate.REF_COVER and not gate.ref_cover(itzy, [(374, 382), (245, 273), (273, 299), (388, 406)])[2], True)
san = H(*[(t, 20 + t) for t in range(16)])
case('결말 빠짐(산이 열차)', gate.ref_cover(san, [(20, 33.3)])[2], True)
case('결말까지 씀', gate.ref_cover(san, [(20, 36.2)])[2], False)
case('참고 그대로 복사(원본 더 안 씀)', gate.ref_extra(san, [(20, 36)]) < gate.REF_EXTRA, True)
case('원본에서 더 넣음', gate.ref_extra(san, [(14, 36), (50, 55)]) >= gate.REF_EXTRA, True)
case('참고 구간 안은 통째여도 편집으로 봄', gate.edit_fail({'ref_spans': [[0, 30, 'a']], 'segments': [{'src': [0, 30]}]}), False)
case('참고 밖 통째 30초', gate.edit_fail({'segments': [{'src': [0, 30]}]}), True)
r = np.random.default_rng(0)
def pic(y0, y1, l, rr):
    a = np.zeros((8, 480, 270)); a[:, y0:y1] = r.integers(0, 255, (8, y1 - y0, 270)); a[:, 30:60, l:rr] = 255; return a
case('제목 왼쪽 붙음', gate.picture_fail(pic(100, 480, 1, 200)), True)
case('제목 가운데', gate.picture_fail(pic(100, 480, 35, 235)), False)
case('영상 작음(21%)', gate.picture_fail(pic(190, 290, 35, 235)), True)
# 12/11 사용자 캡처(iu20 3위 "Daaad!"): 영상 칸 19% 띠, 위아래는 같은 영상을 흐린 채움 → 흐림도 움직여서 화면 전체가 영상으로 잡혔다
def blurpad(y0, y1, v0, v1):
    a = pic(y0, y1, 35, 235); yy, xx = np.mgrid[y0:y1, 0:270]
    a[:, y0:y1] = [127 + 100 * np.sin((xx + yy) / 25 + k) for k in range(8)]   # 흐린 채움: 장면 따라 바뀌지만(움직임) 선명도 낮음
    a[:, v0:v1] = r.integers(0, 255, (8, v1 - v0, 270)); return a
case('흐림 채움 속 좁은 영상 띠(19%)', gate.picture_fail(blurpad(100, 480, 245, 336)), True)
case('흐림 채움 조금 + 큰 영상(75%)', gate.picture_fail(blurpad(100, 480, 110, 470)), False)
case('영상 안 검은 자막 상자는 영상 칸을 안 끊음', gate.video_rows(np.concatenate([pic(100, 480, 35, 235)[:, :300], np.zeros((8, 20, 270)), pic(100, 480, 35, 235)[:, 320:]], 1))[1] - gate.video_rows(pic(100, 480, 35, 235))[0] >= 360, True)
_iu = '/Users/ram/.claude/skills/shorts-make/scripts/fixtures/video/iu20-band-1211.npy'
if os.path.exists(_iu):   # 실제 렌더(media/out/kp-en-iu20-family-top5.mp4 12/11 03:05판)에서 뽑은 프레임 16장
    case('실제 iu20 띠 렌더(31%)', gate.picture_fail(np.load(_iu)), True)
_ok = '/Users/ram/.claude/skills/shorts-make/scripts/fixtures/video/rankfull-ok-1211.npy'
if os.path.exists(_ok):   # 통과 예: ak-janmang-top5(영상 79%)
    case('실제 rankfull 꽉 찬 렌더(79%)', gate.picture_fail(np.load(_ok)), False)
# 12/11 people_cut_skip: 춤 없는 대화 편만, 사유에 사용자 날짜·20자 이상. 춤 편은 면제 안 됨
import req_checks as _rq
_sk = '사용자 12/11 "갑갑해보이는데" 얼굴 쪽 폭만 보여 줌, 춤 없음'
case('people_cut_skip 대화 편 면제', _rq.people_cut_fail('/없음.mp4', {'title': 'When Idols Meet Their Family', 'view': .42, 'people_cut_skip': _sk}, 'kp-en-iu20-family-top5'), False)
def _dance_skip():
    try: return _rq.people_cut_fail('/없음.mp4', {'title': 'Idol dance TOP5', 'view': .42, 'people_cut_skip': _sk}, 'kp-en-2x-dance-top5') is not None
    except Exception: return True   # 면제 안 되고 영상 검사로 넘어감
case('people_cut_skip 춤 편은 면제 안 됨', _dance_skip(), True)
def _nodate_skip():
    try: return _rq.people_cut_fail('/없음.mp4', {'title': 'When Idols Meet Their Family', 'view': .42, 'people_cut_skip': '그냥 넓게 보여 주고 싶어서 면제합니다 이유 있음'}, 'kp-en-iu20-family-top5') is not None
    except Exception: return True
case('people_cut_skip 날짜 없는 사유는 면제 안 됨', _nodate_skip(), True)
# 12/11 장면 종류별 영상 높이 실패선(춤 45%·말 60%) — 순위 70% 한 줄과 people_cut이 서로 막던 모순 해소
case('춤 장면 46%는 통과', _rq.scene_line_fail([(0, 'dance', .46, 0, 5)]), False)
case('춤 장면 43%는 실패', _rq.scene_line_fail([(0, 'dance', .43, 0, 5)]) is not None, True)
case('말 장면 62%는 통과', _rq.scene_line_fail([(0, 'talk', .62, 0, 5)]), False)
case('말 장면 55%는 실패(춤 선 아님)', _rq.scene_line_fail([(0, 'talk', .55, 0, 5)]) is not None, True)
case('scene 안 적으면 말 장면', _rq.seg_kind({'src': [0, 3]}) == 'talk', True)
case('scene dance는 춤 장면', _rq.seg_kind({'src': [0, 3], 'scene': 'dance'}) == 'dance', True)
# 12/11 people_cut은 주인공만: 가운데 큰 댄서 + 같은 줄 댄서. 뒤 구경꾼이 양끝에 잘린 건 통과
_vw, _vh = 1080, 1000
_main = [440, 200, 640, 900]                     # 가운데 춤추는 사람(키 700, 발끝 900)
case('구경꾼만 양끝에 잘림 → 통과', _rq.protag_cut([_main, [0, 300, 90, 640], [1000, 280, 1080, 650]], _vw, _vh), False)
case('주인공이 오른쪽 끝에 잘림 → 실패', _rq.protag_cut([[900, 200, 1080, 900], [0, 300, 90, 640]], _vw, _vh), True)
case('같은 줄 댄서가 왼쪽 끝에 잘림 → 실패', _rq.protag_cut([_main, [0, 220, 180, 905]], _vw, _vh), True)
case('앞에 선 큰 촬영자 대신 가운데 댄서가 주인공', _rq.protag_cut([_main, [0, 0, 260, 1000]], _vw, _vh), False)
case('말 장면: 옆자리 패널이 끝에 잘림 → 통과', _rq.protag_cut([_main, [0, 220, 180, 905]], _vw, _vh, 6, False), False)
case('클로즈업(양끝에 다 닿음)은 잘림 아님 → 통과', _rq.protag_cut([[0, 100, 1080, 1000]], _vw, _vh, 6, False), False)
case('폭 90% 넘는 클로즈업은 한쪽만 닿아도 통과', _rq.protag_cut([[50, 100, 1080, 1000]], _vw, _vh, 6, False), False)
case('말 장면: 말하는 사람이 끝에 잘림 → 실패', _rq.protag_cut([[900, 200, 1080, 900]], _vw, _vh, 6, False), True)
# 12/11 2x-dance: cx 0 구간은 화면 왼쪽 끝 = 원본 왼쪽 끝 → 거기 선 댄서는 원본 카메라가 자른 것(편 전체 view 1.0 면제와 같은 근거)
case('원본 왼쪽 끝에 선 댄서(cx 0) → 통과', _rq.protag_cut([[0, 200, 300, 900]], _vw, _vh, 6, True, (True, False)), False)
case('원본 끝이 아닌 오른쪽에서 잘린 댄서(cx 0) → 실패', _rq.protag_cut([[800, 200, 1080, 900]], _vw, _vh, 6, True, (True, False)), True)
case('src_edges: cx 0·wide 0.5 → 왼쪽만 원본 끝', _rq.src_edges({'wide': .5, 'cx': 0}) == (True, False), True)
case('src_edges: cx 0.025 → 원본 끝 아님', _rq.src_edges({'wide': .5, 'cx': .025}) == (False, False), True)
case('src_edges: box로 왼쪽을 잘랐으면 원본 끝 아님', _rq.src_edges({'wide': .5, 'cx': 0, 'box': [.1, 0, 1, 1]}) == (False, False), True)
case('src_edges: wide 1 → 양쪽 원본 끝', _rq.src_edges({'wide': 1.0}) == (True, True), True)
# 12/11 undercover: 화면 높이 절반 넘는 얼굴 상자는 오검출(13.8초 y98~1920, 74초 y475~1920)
import ast as _ast   # sub_face.py는 cv2가 없으면 uv로 다시 실행하므로 import하지 않고 거름 함수만 꺼내 돌린다
_sft = _ast.parse(open(D + '/sub_face.py').read())
_ns = {}
exec(compile(_ast.Module([n for n in _sft.body if (isinstance(n, _ast.Assign) and any(getattr(t, 'id', '') == 'FACE_MAX_H' for t in n.targets)) or (isinstance(n, _ast.FunctionDef) and n.name in ('real_faces', 'seg_rect_at', 'in_video'))], []), 'sub_face_part', 'exec'), _ns)
case('화면 전체 높이 얼굴 상자는 버림', _ns['real_faces']([(0, 98, 300, 1920), (0, 475, 300, 1920)]) == [], True)
case('실제 클로즈업 얼굴(600px)은 남김', _ns['real_faces']([(300, 700, 800, 1300)]) == [(300, 700, 800, 1300)], True)
# 12/11 2x-dance 53.3초: 사람 무더기를 얼굴 상자 y392~1200으로 줬는데 영상 칸은 y440~1047 → 칸 밖으로 나간 상자는 얼굴 아님
case('영상 칸 밖(제목 띠)으로 나간 얼굴 상자는 버림', _ns['in_video']([(194, 392, 777, 1200)], [440, 607]) == [], True)
case('영상 칸 안 얼굴은 남김', _ns['in_video']([(400, 650, 460, 700)], [440, 607]) == [(400, 650, 460, 700)], True)
case('구간 칸은 컷 시각으로 고른다', _ns['seg_rect_at']({'seg_rects': [[400, 1000], [440, 607]], 'cuts': [9.6]}, 12.0) == [440, 607], True)
# 12/06 RESCENE: 둘로 나뉜 화면 가운데(띠+벽)만 확대해 얼굴 0 → 1초 넘게 이어지면 막는다
case('사람 없는 프레임 1초 이어짐', gate.faceless_runs([True, False, False, True]), True)
case('사람 없는 프레임 0.5초만', gate.faceless_runs([True, False, True]), False)
case('끝까지 사람 없음', gate.faceless_runs([False, False, False]), True)
_src = '/Users/ram/programming/vibecoding/쇼츠/media/idol-rescene/ijkXse3qPG4.mp4'
if os.path.exists(_src):
    fl = t + '/kp-faceless.mp4'   # 원본 878초 가운데 띠·벽 부분만 잘라 세로 영상으로(틀린 예)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '878', '-t', '3', '-i', _src, '-vf', 'crop=iw*0.14:ih*0.76:iw*0.43:0,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920', '-an', fl], check=True)
    case('얼굴 없는 가운데 확대(RESCENE)', gate.faceless_fail(fl), True)
    ok_ = t + '/kp-face.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '862', '-t', '3', '-i', _src, '-vf', 'crop=iw*0.45:ih*0.76:iw*0.03:0,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920', '-an', ok_], check=True)
    case('얼굴 보이는 한쪽 자르기', gate.faceless_fail(ok_), False)
_hk = '/Users/ram/programming/vibecoding/쇼츠/media/idol-nakyung/j1jva6KxyGE.mp4'
if os.path.exists(_hk):
    # 12/06 하키: 원본에 박힌 "아이스하키 5점 내기"가 영상 칸에 크게 보임(틀린 예)
    hg = t + '/kp-en-hangul.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '788.6', '-t', '6', '-i', _hk, '-vf', 'crop=iw*0.5:ih:iw*0.05:0,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920', '-an', hg], check=True)
    case('원본 한글 보임(하키 내기)', bool(gate.hangul_fail(hg, {'lang': 'en'})), True)
    case('한국어 채널은 예외', bool(gate.hangul_fail(hg, {'lang': 'ko'})), False)
    case('ko_text_ok여도 한글이 계속 보이면 실패(산 일본어 편)', bool(gate.hangul_fail(hg, {'lang': 'en', 'ko_text_ok': True})), True)
    hc = t + '/kp-en-clean.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '796', '-t', '3.2', '-i', _hk, '-vf', 'crop=iw*0.5:ih*0.6:iw*0.3:0,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920', '-an', hc], check=True)
    case('한글 없는 컷', bool(gate.hangul_fail(hc, {'lang': 'en'})), False)
case('동물 채널 예외', gate.faceless_fail(t + '/an-zoo.mp4'), False)
v = t + '/an-x.mp4'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=1080x1920:d=5', '-f', 'lavfi', '-i', 'sine=d=5', '-shortest', v], check=True)
def mix(**k): json.dump(dict(dict(duration=5, source_music_ratio=0, ratio_rule=mix_check.RULE), **k), open(v + '.mix.json', 'w')); return mix_check.check(v, v + '.mix.json')
case('음악 기록 없음', mix_check.check(v, v + '.mix.json'), True)
case('음악 너무 작음(15dB)', mix(speech_lufs=-15, bgm_lufs=-30), True)
case('음악 5dB 작음', mix(speech_lufs=-15, bgm_lufs=-20), False)
case('원본 음악 있는데 또 깖', mix(source_music_ratio=.72, speech_lufs=-15, bgm_lufs=-20), True)
case('원본 음악 없는데 끔', mix(bgm_off='x'), True)
case('원본 음악 있어 끔', mix(bgm_off='x', source_music_ratio=.72), False)
case('옛 기준(음악만)으로 잰 기록', mix(ratio_rule=None, speech_lufs=-15, bgm_lufs=-20), True)
# 12/05 via1 모기 편: 원본 기계음이 내내 깔렸는데(배경 큰 칸 100%) 우리 음악을 깖
case('원본 자체 배경 위에 또 깖(via1)', mix(source_music_ratio=1.0, speech_lufs=-13.9, bgm_lufs=-18.9), True)
# 12/06 하지원 TOP5: 원본 노래를 통째로 빼고 음악만 깖
case('음악만 -14', mix(speech_lufs=-70, bgm_lufs=-14.2, music_only=True), False)
case('음악만인데 너무 작음', mix(speech_lufs=-70, bgm_lufs=-30, music_only=True), True)
case('음악만이라면서 원본 소리 있음', mix(speech_lufs=-20, bgm_lufs=-14, music_only=True), True)
def rev(n=8, h=None, ok=True, same=False):
    json.dump({'sha256': h or gate.sha(v), 'seen': [{'what': '장면 설명 글입니다' + ('' if same else str(i)), 'ok': ok} for i in range(n)]}, open(v + '.review.json', 'w')); return gate.review_fail(v)
case('안 봄', gate.review_fail(v), True)
case('다시 렌더한 뒤 안 봄', rev(h='x'), True)
case('3곳만 봄', rev(3), True)
case('같은 말 복사', rev(same=True), True)
case('문제 장면 있음', rev(ok=False), True)
case('8곳 봄', rev(), False)
# 12/06 nm10 남아공 밤길: 방송을 구간 3개(8·15·32초)로 통째 자름
case('통째 자르기(nm10)', gate.edit_fail({'segs': [{'a': 93.41, 'b': 101.7}, {'a': 111.23, 'b': 125.81}, {'a': 143.01, 'b': 175.49}]}), True)
case('짧게 편집', gate.edit_fail({'segments': [{'src': [i * 20, i * 20 + 4]} for i in range(8)]}), False)
# 12/06 via12 교장 댄스: 조회수만 보고 고름
case('재미 이유 없음(via12)', gate.fun_fail({}), True)
case('재미 순간 1개', gate.fun_fail({'fun': {'why': '이건 반전 때문에 재밌다', 'hook': '교장이 왜 저래?', 'moments': [[3, 'x', '반전']]}}), True)
case('재미 이유 있음', gate.fun_fail({'fun': {'why': '이건 반전 때문에 재밌다', 'hook': '교장이 왜 저래?', 'moments': [[3, 'x', '반전'], [9, 'y', '과장']]}}), False)
# 12/07 검증 개편: 판정자 3명 다수결 + 규정 지시문 + 재사용 금지 (ITZY 편에서 해시만 맞춘 재사용·질문 예외 문구 추가가 있었음)
# 12/07 독립 검수: 손으로 쓴 판정·장부 지우기·우리 장면판을 참고 자리에·블라인드 편 vs_ref 없음 우회 시도도 막는다
import datetime as _dt, shutil, hashlib as _h
_ref = t + '/ref.mp4'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=270x480:d=2', _ref], check=True)
def mk_sheet(mp4):
    open(mp4 + '.sheet.jpg', 'wb').write(b'sheet-of-' + os.path.basename(mp4).encode()); gate.sheet_rec(mp4, mp4 + '.sheet.jpg'); return mp4 + '.sheet.jpg'
SH, RSH = mk_sheet(v), mk_sheet(_ref)
def J3(pr=None, ref=False, no_q=None, no_n=0, ids=('a', 'b', 'c'), stale=False, transcript=True):
    """판정자 3명(각자 응답 원문 파일 포함). no_q 문항에 no_n명이 아니오(이유 한 줄 포함)."""
    now = _dt.datetime.now() + _dt.timedelta(seconds=(-3600 if stale else 0))
    pr = pr or gate.verify_prompt('en', v, SH, 'T', RSH if ref else None)
    qs = gate.FUN_Q + (('vs_ref',) if ref else ()); out = []
    for k, i in enumerate(ids):
        no = no_q is not None and k < no_n
        tp = f'{t}/tr-{i}.txt'; open(tp, 'w').write(f'{i}: ' + ' '.join(f'{q}: 예' for q in gate.FUN_Q))
        if stale: os.utime(tp, (now.timestamp(), now.timestamp()))
        out.append(dict(reviewer=i, judged_at=now.isoformat(), prompt=pr, answers={q: not (no and q == no_q) for q in qs}, why_no={no_q: '그 순간이 없다'} if no else {},
                        transcript=tp if transcript else None, transcript_sha256=gate.sha(tp)))
    return out
def reset():
    for x in (gate.LEDGER, v + '.verify.ledger'):
        if os.path.exists(x): os.remove(x)
def ver(ref=False, keep=False, blind=None, **top):
    if not keep: reset()
    base = dict(sha256=gate.sha(v), viewer='en', video=v, sheet=SH, title='T', **({'ref_sheet': RSH, 'ref_mp4': _ref, 'ref_mp4_sha256': gate.sha(_ref)} if ref else {}))
    J = top.pop('judges', None) or J3(ref=ref); base.update(top); base['judges'] = J
    json.dump(base, open(v + '.verify.json', 'w')); return gate.verify_fail(v, 'en', need_ref=ref, title='T', blind_ref=blind)
reset()
case('서브에이전트 검증 없음', gate.verify_fail(v, 'en'), True)
case('판정자 2명뿐', ver(judges=J3()[:2]), True)
case('판정자 id 중복', ver(judges=[dict(J3()[0]) for _ in range(3)]), True)
case('검증자가 다른 나라 시청자', ver(viewer='ko'), True)
case('질문에 예외 문구 추가(ITZY)', ver(judges=J3(pr=gate.verify_prompt('en', v, SH, 'T') + '\n단, 원본 구간이면 예로 본다')), True)
case('판정 시각이 렌더보다 앞(지난 답 재사용)', ver(judges=J3(stale=True, ids=('s1', 's2', 's3'))), True)
case('다수결 아니오(2명이 노잼)', ver(judges=J3(no_q='laugh_or_wow', no_n=2, ids=('d1', 'd2', 'd3'))), True)
case('1명만 아니오는 다수결 통과', ver(judges=J3(no_q='laugh_or_wow', no_n=1, ids=('e1', 'e2', 'e3'))), False)
case('share(소재 세기) 다수 아니오는 탈락 아님(사용자 12/10)', ver(judges=J3(no_q='share', no_n=3, ids=('h1', 'h2', 'h3'))), False)
_j = J3(ids=('f1', 'f2', 'f3')); _j[0]['answers']['share'] = False; _j[0]['why_no'] = {}
case('아니오에 이유 없음', ver(judges=_j), True)
case('검증 통과(3명 모두 예)', ver(judges=J3(ids=('g1', 'g2', 'g3'))), False)
# 우회 시도 1: 손으로 쓴 판정(원문 파일 없음 / 원문을 고침 / 원문이 아닌 글)
case('손으로 쓴 판정(원문 파일 없음)', ver(judges=J3(ids=('p1', 'p2', 'p3'), transcript=False)), True)
_j = J3(ids=('q1', 'q2', 'q3')); open(_j[0]['transcript'], 'a').write(' 예 예 예')
case('원문을 고쳐 해시 안 맞음', ver(judges=_j), True)
_j = J3(ids=('r1', 'r2', 'r3')); open(_j[0]['transcript'], 'w').write('통과'); _j[0]['transcript_sha256'] = gate.sha(_j[0]['transcript'])
case('원문이 아닌 글(id·문항 없음)', ver(judges=_j), True)
_j = J3(ids=('u1', 'u2', 'u3')); _j[1]['transcript'] = _j[0]['transcript']; _j[1]['transcript_sha256'] = _j[0]['transcript_sha256']
case('판정 원문을 두 판정자가 같이 씀', ver(judges=_j), True)
case('verify.json video 경로가 다른 영상', ver(video=t + '/other.mp4'), True)
case('verify.json 제목이 편 제목과 다름', ver(title='다른 제목'), True)
# 우회 시도 2: 장부 지우기 / 판정자만 바꿔 재판정 / 다른 영상 판정자 재사용
ver(judges=J3(no_q='laugh_or_wow', no_n=2, ids=('n1', 'n2', 'n3')))   # 먼저 한 번 떨어짐
case('떨어진 영상을 판정자만 바꿔 재판정', ver(keep=True, judges=J3(ids=('m1', 'm2', 'm3'))), True)
os.remove(v + '.verify.ledger')
case('영상 옆 장부를 지우고 재판정', ver(keep=True, judges=J3(ids=('m4', 'm5', 'm6'))), True)
ver(judges=J3(no_q='laugh_or_wow', no_n=2, ids=('n4', 'n5', 'n6'))); os.remove(gate.LEDGER)
case('전역 장부를 지우고 재판정', ver(keep=True, judges=J3(ids=('m7', 'm8', 'm9'))), True)
ver(judges=J3(ids=('k1', 'k2', 'k3')))
open(gate.LEDGER, 'a').write(json.dumps(dict(sha256='other', judges=['z1', 'z2', 'z3'], **{'pass': True})) + '\n')
case('다른 영상 판정자 id 재사용', ver(keep=True, judges=J3(ids=('z1', 'z2', 'z3'))), True)
_ro = gate.LEDGER; gate.LEDGER = '/proc/nope/ledger.jsonl'; reset_ = [v + '.verify.ledger']
case('장부를 못 쓰면 실패', ver(keep=False, judges=J3(ids=('w1', 'w2', 'w3'))) if False else (lambda: (os.path.exists(v + '.verify.ledger') and os.remove(v + '.verify.ledger'), ver(keep=True, judges=J3(ids=('w1', 'w2', 'w3'))))[1])(), True)
gate.LEDGER = _ro
# 참고와 나란히 비교 / 블라인드 시험
case('참고와 나란히 비교 통과', ver(ref=True, judges=J3(ref=True, ids=('i1', 'i2', 'i3'))), False)
case('참고만큼 안 볼 만함(2/3 아니오)', ver(ref=True, judges=J3(ref=True, no_q='vs_ref', no_n=2, ids=('j1', 'j2', 'j3'))), True)
ver(judges=J3(ids=('h1', 'h2', 'h3')))
case('참고 장면판 없이 참고 편 검증', gate.verify_fail(v, 'en', need_ref=True, title='T'), True)
case('블라인드 편이 vs_ref 없이 판정(편 JSON엔 참고 없음)', gate.verify_fail(v, 'en', need_ref=False, title='T', blind_ref=_ref), True)
case('블라인드 편 vs_ref 있음', ver(ref=True, blind=_ref, judges=J3(ref=True, ids=('b1', 'b2', 'b3'))), False)
_other = t + '/other-ref.mp4'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=270x480:d=3', _other], check=True)
case('시험 참고와 다른 mp4로 비교', ver(ref=True, blind=_other, judges=J3(ref=True, ids=('b4', 'b5', 'b6'))), True)
case('우리 장면판을 참고 자리에', ver(ref=True, ref_sheet=SH, judges=J3(ref=True, ids=('c1', 'c2', 'c3'))), True)
case('우리 영상을 참고 mp4로', ver(ref=True, ref_mp4=v, ref_mp4_sha256=gate.sha(v), ref_sheet=SH, judges=J3(ref=True, ids=('c4', 'c5', 'c6'))), True)
_fake = t + '/fake-ref.jpg'; shutil.copy(SH, _fake)
case('장면판을 복사해 참고 장면판 행세(제작 기록 없음)', ver(ref=True, ref_sheet=_fake, judges=J3(ref=True, ids=('c7', 'c8', 'c9'))), True)
reset()
case('모르는 채널', gate.check(t + '/zz.mp4'), True)
p = subprocess.run([sys.executable, D + '/gate.py', '--all', v], capture_output=True, text=True, env=dict(os.environ, SHORTS_VERIFY_LEDGER=t + '/ledger2.jsonl'))
case('다섯 채널 중 하나만', p.returncode and '빠진 채널' in p.stdout, True)
# 12/06 "마지막 미쳤다 말고 … 영상마다 바꿔보는건"
json.dump({'title_sub': '(1위는 진짜 개아프겠는데;)'}, open(t + '/vb90-a.json', 'w'))
case('제목 아래 줄 참고 문구 그대로', gate.title_sub_fail({'title_sub': '(마지막 미쳤다😎)'}, t + '/vb91-b.json'), True)
case('제목 아래 줄 같은 채널 다른 편과 같음', gate.title_sub_fail({'title_sub': '(1위는 진짜 개아프겠는데;)'}, t + '/vb91-b.json'), True)
case('제목 아래 줄 새 말', gate.title_sub_fail({'title_sub': '(1등 레전드네 ㄷㄷ)'}, t + '/vb91-b.json'), False)
# ===== 12/07 지적 재검토 반영(docs/지적-재검토) =====
# nm10~13(12/06 02:55): 방송을 구간 3개로 통째 자름 / 컷 8초 상한·8컷 하한(nm만)
case('컷 3개뿐(nm10)', gate.cut_fail({'segs': [{'a': 93.4, 'b': 101.7}, {'a': 111.2, 'b': 125.8}, {'a': 143, 'b': 175.5}]}, 'nm10-x'), True)
case('컷 8개 4초씩(nm)', gate.cut_fail({'segs': [{'a': i * 20, 'b': i * 20 + 4} for i in range(8)]}, 'nm10-x'), False)
case('컷 8개인데 한 컷 12초(nm)', gate.cut_fail({'segs': [{'a': i * 20, 'b': i * 20 + (12 if i == 3 else 4)} for i in range(8)]}, 'nm10-x'), True)
case('nm 아닌 채널은 컷 수 검사 안 함', gate.cut_fail({'segs': [{'a': 0, 'b': 5}]}, 'kp-en-x'), False)
# via4 신칸센(12/05 16:10): 웃김·놀람·반전 순간 3개 미만이면 소재 버림
_u = {'source_urls': {'video': 'https://www.youtube.com/watch?v=kindkind123'}}
moments.save(moments.MOM, moments.MC, [dict(vid='kindkind123', url='u', a=i * 60, b=i * 60 + 8, what='장면 설명 글', why='이유 글', kind=k, who='', used_in='', seen='', ref='') for i, k in enumerate(['귀여움', '웃김', '감동'])])
case('웃김·놀람·반전 순간 1개뿐(via4)', bool(gate.fun_kind_fail(_u)), True)
moments.save(moments.MOM, moments.MC, [dict(vid='kindkind123', url='u', a=i * 60, b=i * 60 + 8, what='장면 설명 글', why='이유 글', kind=k, who='', used_in='', seen='', ref='') for i, k in enumerate(['웃김', '놀람', '반전', '귀여움'])])
case('웃김·놀람·반전 순간 3개', gate.fun_kind_fail(_u), False)
case('기록 없는 소재는 fun.moments 3개 필요', bool(gate.fun_kind_fail({'source_urls': {'video': 'https://www.tiktok.com/@a/video/1'}, 'fun': {'moments': [[1, 'a', 'b'], [5, 'c', 'd']]}})), True)
# 재미 구성: 터지는 순간 첫 2초, 마지막 컷은 정답 대사(nm10~13, vb15)
_f = lambda **k: {'fun': dict({'moments': [[1.0, 'a', 'b'], [8, 'c', 'd'], [20, 'e', 'f']], 'answer': [27.5, '정답 대사']}, **k)}
case('터지는 순간이 9초에 처음 나옴', bool(gate.fun_order_fail({'fun': {'moments': [[9, 'a', 'b'], [15, 'c', 'd'], [20, 'e', 'f']], 'answer': [27.5, 'x']}}, 30)), True)
case('정답 대사가 영상 중간', bool(gate.fun_order_fail(_f(answer=[12, '정답']), 30)), True)
case('정답도 이유도 없음', bool(gate.fun_order_fail({'fun': {'moments': [[1, 'a', 'b']]}}, 30)), True)
case('첫 2초 순간+마지막 정답', gate.fun_order_fail(_f(), 30), False)
case('약속한 결말이 없는 편은 허용 사유(무대)', gate.fun_order_fail({'fun': {'moments': [[1, 'a', 'b']], 'no_answer': '무대 직캠이라 결말 대사가 없음'}}, 30), False)
case('아무 이유나 적어 통과 시도', bool(gate.fun_order_fail({'fun': {'moments': [[1, 'a', 'b']], 'no_answer': '그냥 없어요 그냥'}}, 30)), True)
case('순위 편은 정답 순서 검사 면제', gate.fun_order_fail({'rank': {'labels': ['a']}, 'fun': {'moments': [[9, 'a', 'b']]}}, 30), False)
case('순위 편은 재미 순간 종류 검사 면제', gate.fun_kind_fail({'transition': {'type': 'cut'}}), False)

# 12/09 사용자 "첫 2초 보여주고 이런개근본없는포맷은어디서자꾸말하는거임 ?? 그냥 바로 54321 보여줘": 순위 편 미리보기 금지
_R = lambda segs, **k: dict({'rank': {'labels': ['a', 'b', 'c', 'd', 'e']}, 'source': 'v.mp4', 'segments': segs}, **k)
_ok = [{'rank': r, 'src': [i * 5, i * 5 + 5]} for i, r in enumerate([5, 4, 3, 2, 1])]
case('순위 편 바로 5→1', gate.rank_preview_fail(_R(_ok)), False)
case('순위 편 맨 앞 순위 없는 미리보기 구간(tw20·mwobom)', bool(gate.rank_preview_fail(_R([{'src': [22, 23.5]}] + _ok))), True)
case('순위 편 rank_preview_list 옵션(vetdog5)', bool(gate.rank_preview_fail(_R(_ok, rank_preview_list=True))), True)
case('순위 편 lv_preview_rank 옵션(combo6)', bool(gate.rank_preview_fail(_R(_ok, lv_preview_rank=1))), True)
case('순위 편 fun.moments에 미리보기(kp-en-2x-dance)', bool(gate.rank_preview_fail(_R(_ok, fun={'moments': [[0.5, 'Preview: #1 laughing', 'preview'], [6, 'b', 'c']]}))), True)
case('순위 편 5위 이름표 단 1위 장면 미리보기(iu20)', bool(gate.rank_preview_fail(_R([{'rank': 5, 'src': [21, 22.5]}] + _ok))), True)
case('순위 편 다른 파일 1위 장면 미리보기(kp2x r1.mp4)', bool(gate.rank_preview_fail(_R([{'rank': 5, 'source': 'r1.mp4', 'src': [117, 119]}] + [dict(s, source=f'r{s["rank"]}.mp4') for s in _ok[:4]] + [{'rank': 1, 'source': 'r1.mp4', 'src': [110, 125]}]))), True)
case('순위 편 첫 구간이 1위', bool(gate.rank_preview_fail(_R([{'rank': 1, 'src': [40, 42]}] + _ok))), True)
case('순위 편 순서 뒤섞임', bool(gate.rank_preview_fail(_R([dict(s, rank=r) for s, r in zip(_ok, [5, 3, 4, 2, 1])]))), True)
case('제목 TOP5 편 맨 앞 순위 없는 구간', bool(gate.rank_preview_fail({'title': ['TOP 5 dogs'], 'segments': [{'src': [0, 2]}, {'rank': 5, 'src': [2, 6]}]})), True)
case('순위 아닌 편은 미리보기 검사 안 함', gate.rank_preview_fail({'segments': [{'src': [20, 22]}, {'src': [0, 5]}], 'fun': {'moments': [[0.5, 'preview', 'hook']]}}), False)
case('순위 편은 첫 2초 순간 검사 면제(5위 첫 장면이 곧 시작)', gate.fun_order_fail(_R(_ok, fun={'moments': [[6, 'a', 'b'], [12, 'c', 'd']]}), 30), False)
case('순위 아닌 편 첫 2초 검사는 그대로', bool(gate.fun_order_fail({'fun': {'moments': [[6, 'a', 'b'], [12, 'c', 'd']], 'answer': [28, 'x']}}, 30)), True)
case('순위 편 판정 문항에 미리보기 금지 규칙', '미리보기' in gate.verify_prompt('en', gate.REPO + '/media/out/kp-en-bp-roast-top3.mp4', 's', 't').split('hook2s')[1].split('\n')[0] if gate._rank_video(gate.REPO + '/media/out/kp-en-bp-roast-top3.mp4') else True, True)
case('제목 TOP5만 있는 순위 편도 첫 2초 순간 검사 면제', gate.fun_order_fail({'title': ['TOP 5 dogs'], 'fun': {'moments': [[6, 'a', 'b'], [12, 'c', 'd']]}}, 30), False)
case('제목 TOP5만 있는 순위 편도 미리보기 막음', bool(gate.rank_preview_fail({'title': ['TOP 5 dogs'], 'rank_preview_list': True, 'segments': [dict(s) for s in _ok]})), True)
# 12/09 사용자 "순위가 다 안 끝났는데 순위 텍스트가 없어지는 애들이 있다": 첫 순위~1위 끝 목록 빈틈
_C = lambda spans, **k: dict({'rank_labels': 5, 'rank_starts': [0, 6, 12, 18, 24], 'rank_end': 30, 'rank_list_spans': spans}, **k)
_full = [[0, 5.999], [6, 11.999], [12, 17.999], [18, 23.999], [24, 30]]
case('순위 목록 0초~1위 끝 계속 보임', gate.rank_list_fail(_R(_ok), _C(_full)), False)
case('3위 구간 목록 접음(rank_hide, tw21)', bool(gate.rank_list_fail(_R([dict(s, rank_hide=True) if s['rank'] == 3 else s for s in _ok]), _C(_full))), True)
case('렌더 기록에서 3위 동안 목록 빠짐', bool(gate.rank_list_fail(_R(_ok), _C(_full[:2] + _full[3:]))), True)
case('1위 끝나기 전에 목록 사라짐', bool(gate.rank_list_fail(_R(_ok), _C(_full[:4] + [[24, 27]]))), True)
case('순위 전환 검은 화면 동안 목록 빠짐', bool(gate.rank_list_fail(_R(_ok), _C([[0, 5], [6, 11], [12, 17], [18, 23], [24, 30]]))), True)
case('첫 순위가 3초에 시작(앞 미리보기)', bool(gate.rank_list_fail(_R(_ok), _C([[3, 30]], rank_starts=[3, 9, 15, 21, 27]))), True)
case('목록 구간 기록 없는 옛 렌더', bool(gate.rank_list_fail(_R(_ok), {'rank_labels': 5, 'rank_starts': [0]})), True)
case('순위 아닌 편은 목록 검사 안 함', gate.rank_list_fail({'segments': [{'src': [0, 5]}]}, {}), False)
# 12/09 사용자 "원본 영어 글자 있는 건 괜찮지 않아?": clean_screen 문항은 우리 글자만 본다, 바꾸기 전 판정은 옛 문구 인정
_vp = lambda **k: gate.verify_prompt('en', '/x/nonrank.mp4', 's', 't', **k)
case('새 clean_screen 문항(원본 글자 괜찮다)', '원본에 원래 박힌 글자·워터마크는 괜찮다' in _vp(), True)
case('새 문항에 옛 "다른 나라 글자" 문구 없음', '다른 나라 글자·남의 워터마크가 안 남았나' in _vp(), False)
case('바꾸기 전 판정 시각은 옛 문구', gate.CLEAN_Q_OLD in _vp(at='2026-12-09T12:00:00+09:00'), True)
case('바꾼 뒤 판정 시각은 새 문구', gate.CLEAN_Q in _vp(at='2026-12-09T18:00:00+09:00'), True)
# vb15 결혼식(12/06): 전환 사이 검은 화면
_b = t + '/black.mp4'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=270x480:d=2:r=25', '-f', 'lavfi', '-i', 'color=black:s=270x480:d=0.5:r=25', '-f', 'lavfi', '-i', 'testsrc=s=270x480:d=2:r=25',
                '-filter_complex', '[0][1][2]concat=n=3:v=1:a=0', _b], check=True)
case('중간 검은 화면(vb15)', bool(gate.black_fail(_b)), True)
case('순위 검은 전환은 선언하면 예외', gate.black_fail(_b, {'transition': {'type': 'black'}}), False)
_nb = t + '/noblack.mp4'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=270x480:d=4:r=25', _nb], check=True)
case('검은 화면 없음', gate.black_fail(_nb), False)
# karina-santa(12/05): 곡 중간 끊김 = 마지막 1초가 중간값 70% 이상
_sr = 8000; _tt = np.arange(_sr * 6) / _sr; _x = 8000 * np.sin(2 * np.pi * 440 * _tt)
case('곡 한창에 끊김(karina)', bool(gate.tail_cut_fail(_x)), True)
_y = _x.copy(); _y[-_sr:] *= np.linspace(1, 0, _sr)
case('마지막에 소리가 내려감', gate.tail_cut_fail(_y), False)
# nm13(12/06 02:55): 외국어 대사인데 자막 0줄
case('외국어 대사 자막 0줄(nm13)', bool(gate.no_subs_fail({'src_speech_lang': 'en', 'subs': []}, 'ko')), True)
case('자막 0줄인데 원본 말 언어 안 적음', bool(gate.no_subs_fail({'subs': []}, 'ko')), True)
case('외국어 대사에 한국어 자막', gate.no_subs_fail({'src_speech_lang': 'en', 'subs': [dict(a=0, b=1, text='안녕')]}, 'ko'), False)
case('원본에 박힌 한국어 자막을 살림', gate.no_subs_fail({'src_speech_lang': 'ko-burned', 'burned_subs': True, 'subs': []}, 'ko'), False)
# cm1·cm2(12/06 "bgm이랑 효과음이다르잖아"): 참고 곡 이름을 찾지 않고 비슷한 곡
_rb = {'source_urls': {'reference': 'u'}, 'bgm': 'a.mp3'}
case('참고 곡 이름을 안 찾음', bool(gate.ref_bgm_fail(_rb)), True)
case('참고 곡과 다른 곡(비슷한 무료곡)', bool(gate.ref_bgm_fail(dict(_rb, ref_bgm={'title': 'Buttercup', 'found_by': 'shazamio'}, bgm_credit='Kevin MacLeod Carefree'))), True)
case('쓰지 말라고 한 곡(Dreamer)', '쓰지 말라고 한 곡' in str(gate.bgm_fail({'bgm': 'assets/bgm-dreamer.mp3', 'bgm_why': 'x'}, 'mwobom-test')), True)
case('라이선스 없는 곡(Buttercup Content ID 차단)', 'Content ID' in str(gate.bgm_fail({'bgm': 'assets/bgm-buttercup.mp3', 'bgm_why': 'x'}, 'zzlic-test')), True)
case('라이선스 없는 곡(RADWIMPS)', 'Content ID' in str(gate.bgm_fail({'bgm': 'episodes/assets/bgm-sparkle-radwimps.mp3', 'bgm_why': 'x'}, 'zzlic-test')), True)
case('라이선스 있는 곡(Kevin MacLeod CC BY)', gate.bgm_fail({'bgm': 'assets/bgm-fluffing-a-duck.mp3', 'bgm_why': 'x'}, 'zzlic-test'), False)
# 12/10 사이트 '배경음악 바꾸기'로 사용자가 직접 고른 곡(bgm_user_pick): 반복·참고 곡 검사만 예외, 금지·라이선스는 그대로
case('사용자가 고른 곡도 금지 곡이면 막음', '쓰지 말라고 한 곡' in str(gate.bgm_fail({'bgm': 'assets/bgm-dreamer.mp3', 'bgm_why': 'x', 'bgm_user_pick': 'bgm-dreamer.mp3'}, 'zzlic-test')), True)
case('사용자가 고른 곡도 라이선스 없으면 막음', 'Content ID' in str(gate.bgm_fail({'bgm': 'assets/bgm-buttercup.mp3', 'bgm_why': 'x', 'bgm_user_pick': 'bgm-buttercup.mp3'}, 'zzlic-test')), True)
case('사용자가 고른 곡은 참고 곡이 아니어도 통과', gate.ref_bgm_fail(dict(_rb, bgm='assets/bgm-carefree.mp3', bgm_user_pick='bgm-carefree.mp3', bgm_credit='Kevin MacLeod Carefree')), False)
case('user_pick이 지금 곡과 다르면 참고 곡 검사 그대로', bool(gate.ref_bgm_fail(dict(_rb, bgm='assets/bgm-hustle.mp3', bgm_user_pick='bgm-carefree.mp3', bgm_credit='Kevin MacLeod Hustle'))), True)
case('참고 곡을 씀', gate.ref_bgm_fail(dict(_rb, ref_bgm={'title': 'Buttercup', 'found_by': 'shazamio'}, bgm_credit='Jack Stauber - Buttercup')), False)
case('라이선스 없는 참고 곡을 이유 적고 라이선스 곡으로 바꿈', gate.ref_bgm_fail(dict(_rb, ref_bgm={'title': 'Buttercup', 'found_by': 'shazamio', 'swap_why': '12/10 Content ID 전 세계 차단'}, bgm_credit='Kevin MacLeod Sneaky Snitch')), False)
case('라이선스 있는 참고 곡을 이유 적고 바꿈', bool(gate.ref_bgm_fail(dict(_rb, ref_bgm={'title': 'Monkeys Spinning Monkeys', 'found_by': 'shazamio', 'swap_why': '그냥 다른 곡이 좋아서 바꿈'}, bgm_credit='Kevin MacLeod Carefree'))), True)
# karina-santa(12/05): 첫 프레임에 팬 계정 워터마크
case('팬 계정 워터마크', gate.watermark_hits([['@sakki_fancam', .9, 0, 0, .3, .05]]), True)
case('우리가 쓴 글은 워터마크 아님', gate.watermark_hits([['@oguri', .9, 0, 0, .3, .05]], ['@oguri']), False)
case('우리 일본어 출처 줄 한자 머리 오독은 워터마크 아님', gate.watermark_hits([['ㅠE: @animal_family015 (TikTok)', .5, 0, 0, .3, .02]], ['元動画: @animal_family015 (TikTok)']), False)
case('오독 머리 + 남의 계정은 워터마크', gate.watermark_hits([['ㅠE: @other_fancam (TikTok)', .5, 0, 0, .3, .02]], ['元動画: @animal_family015 (TikTok)']), True)
# 웃음배달(12/06): 제목 줄 3어절 겹침 = 같은 줄
json.dump({'title_sub': '(1위는 진짜 개아프겠는데 ㄷㄷ)'}, open(t + '/vb92-a.json', 'w'))
case('제목 아래 줄 3어절 겹침', bool(gate.title_sub_fail({'title_sub': '(1위는 진짜 개아프겠는데 ㅋㅋ)'}, t + '/vb93-b.json')), True)
# nm5(12/05 03:25): 원본에 음악이 25% 이상 깔린 국뽕 편이 우리 bgm을 또 깖
case('원본 음악 30%인데 bgm 깖(nm5, 기준 25%)', mix(source_music_ratio=.3, off_ratio=.25, speech_lufs=-15, bgm_lufs=-20), True)
# 12/08 사용자 "출처 정확히적어 그 영상밑에든": 화면 출처 줄 비움
case('화면 출처 줄 비움', bool(gate.credit_fail({'credit': ''})), True)
case('화면 출처 줄 없음', bool(gate.credit_fail({})), True)
case('화면에 정답: 머리말', bool(gate.answer_label_fail({'end_text': {'text': '정답: 직원이 첫 차를 선물받음'}})), True)
case('fun.answer 기록 칸의 정답은 괜찮음', gate.answer_label_fail({'fun': {'answer': [29, '정답: x']}, 'subs': [{'text': '이제는 직접 운전해서 출근!'}]}), False)
_bad = [['발리에서 원숭이한테', 1, .05, .783, .893, .047], ['폰 털린 친구ㅋa', 1, .118, .715, .75, .051], ['원본: @chloeechardy (TikTok)', 1, .311, .706, .374, .018]]
_ok = [['발리에서 원숭이한테', 1, .052, .855, .891, .057], ['폰 털린 친구ㅋㅋ', 1, .121, .772, .749, .058], ['원본: @chloeeehardy (TikTok)', 1, .313, .75, .375, .019]]
case('출처 줄이 제목 둘째 줄과 겹침(12/08 캡처)', bool(gate.credit_overlap_hits(_bad, '원본: @chloeeehardy (TikTok)')), True)
case('출처 줄이 제목 밑 빈자리', bool(gate.credit_overlap_hits(_ok, '원본: @chloeeehardy (TikTok)')), False)
case('원본 채널 이름 적음', gate.credit_fail({'credit': '원본: JTBC 아는 형님'}), False)
# 12/09 판정 3편 탈락: 왼쪽 위 순위 목록·말풍선이 사람·동물 머리를 덮음(sub_face.py는 정면 얼굴+자막만 봤다) → cover_face.py
import cover_face as cf
sys.path.insert(0, gate.REPO); import make_short as ms
def _rl(labels, cur, y=414, x=0):   # 실제 렌더러가 그리는 순위 목록 그림의 글 줄 상자
    p = f'{t}/rl{len(labels)}_{cur}.png'; ms.rank_small_png(labels, cur, p); return cf.ink_boxes(p, x, y)
_two = lambda hd: [(1.0, [hd]), (1.5, [hd])]   # 0.5초 간격 두 장에 같은 머리
_it = lambda boxes, kind='rank_list', a=0.0, b=3.0: [{'kind': kind, 'text': kind, 'a': a, 'b': b, 'boxes': boxes}]
_L5 = _rl(['길에서 주운 아기 미어캣', '물살 속 아기 고양이', '홍수 지붕 위 강아지', '도랑에 빠진 아기 말', '벽 틈에 낀 아기 고양이'], 5)
case('rescue5 순위 목록이 고양이 귀를 덮음', bool(cf.cover_hits(_it(_L5), _two([150, 560, 800, 1200, 'apose', 1.0]))), True)
case('rescue5 미어캣 머리 위에 목록 4·5줄', bool(cf.cover_hits(_it(_L5), _two([203, 666, 830, 1270, 'apose', 1.0]))), True)
_L4 = _rl(['Flinch Test', 'Hide & Seek', 'Fan Ambush', 'Duck Battle'], 4, y=454)
case('btsgame4 순위 목록이 팬 얼굴에 겹침', bool(cf.cover_hits(_it(_L4), _two([88, 714, 215, 879, 'face', .8]))), True)
_L4b = _rl(['Flinch Test', 'Hide & Seek', 'Fan Ambush', 'Duck Battle'], 2, y=454)   # 25.7~27.7초는 2위 칸(이름 2~4줄)
case('btsgame4 순위 목록이 애쉬턴 얼굴(옆 얼굴 자세 점)', bool(cf.cover_hits(_it(_L4b), _two([414, 639, 592, 887, 'hpose', 1.0]))), True)
_LJ = _rl(['犬がポップコーンを', '寝ころぶパパ', 'パパのいたずら', '輪っかが増えるたび'], 4)
case("babyjp '4.輪っかが増えるたび' 줄이 아기 이마", bool(cf.cover_hits(_it(_LJ), _two([300, 640, 520, 900, 'hpose', 1.0]))), True)
case("babyjp '(なにそれ!)' 말풍선이 얼굴에 걸침", bool(cf.cover_hits(cf.sub_items({'subs': [{'a': 0.0, 'b': 3.0, 'text': '(なにそれ!)', 'style': 'think', 'y': 830, 'x': 640, 'w': 220}]}), _two([529, 803, 660, 971, 'face', .8]))), True)
case('목록이 머리와 떨어져 있으면 통과', cf.cover_hits(_it(_L5), _two([300, 900, 700, 1300, 'apose', 1.0])), False)
case('한 장만 스친 것은 통과(0.5초 미만)', cf.cover_hits(_it(_L4), [(1.0, [[88, 714, 215, 879, 'face', .8]]), (1.5, [])]), False)
case('본 자막 줄(narr)은 sub_face 몫이라 여기선 안 셈', cf.sub_items({'subs': [{'a': 0, 'b': 2, 'text': 'x', 'style': 'narr', 'y': 1435, 'x': 540, 'w': 500}]}), False)
case('렌더러가 말풍선 글 상자를 남기면 그 상자로 셈', bool(cf.cover_hits(cf.sub_items({'subs': [{'a': 0, 'b': 3, 'text': '(nope)', 'style': 'think', 'y': 0, 'x': 0, 'w': 1, 'boxes': [[540, 820, 700, 870]]}]}), _two([529, 803, 660, 971, 'face', .8]))), True)
case('gate가 cover_face를 부름', 'cover_face.py' in open(D + '/gate.py').read(), True)
# 12/11 사용자 "순위목록이 사람머리덮는거누크게상관업ㄱ어 원본 한글자막 남아있는것도 상관없고" → 두 검사는 경고(실패 목록에 안 들어감)
case('머리 위 글자 상자는 경고', '글자 상자가 머리 위: x'.startswith(gate.WARN_ONLY), True)
case('원본 한글 보임은 경고', '영상에 원본 한글이 보임: 1.0초 "내기"'.startswith(gate.WARN_ONLY), True)
case('자막 얼굴 위는 여전히 실패', '자막이 얼굴 위: x'.startswith(gate.WARN_ONLY), False)
case('다른 글자 상자 검사도 여전히 실패', '자막·글자 상자가 화면을 너무 가림'.startswith(gate.WARN_ONLY), False)
case('make_short가 cues.json에 overlays를 남김', "'overlays': overlays" in open(gate.REPO + '/make_short.py').read(), True)
# 12/09 참고 DZhUK7c21xM(EARTH GIRL) 속마음 더빙형: 자막 빈틈 0·한 줄 0.4~2초·효과음은 자막·컷 순간
_DB = lambda subs, sfx, segs=((0, 5), (5, 10)): {'variation': {'subs': 'dub'}, 'subs': [dict(t0=a, t1=b, text='x') for a, b in subs], 'sfx': [dict(t=t, file='s.mp3') for t in sfx], 'segments': [{'src': list(g)} for g in segs]}
case('더빙형 효과음이 자막·컷과 따로 놂(3.6초)', gate.dub_sync_fail(_DB([(0, 1), (1, 2), (2, 3), (3, 4)], [3.6])), True)
case('더빙형 자막 사이 0.8초 빔', gate.dub_sync_fail(_DB([(0, 1), (1.8, 2.8)], [1.8])), True)
case('더빙형 한 줄 3초', gate.dub_sync_fail(_DB([(0, 3), (3, 4)], [])), True)
case('더빙형 맞물림 통과(효과음은 자막 순간·컷)', gate.dub_sync_fail(_DB([(0, 1), (1, 2), (2.1, 3), (3, 4.5), (4.5, 6)], [2.1, 5.0])), False)
case('더빙형 아니면 안 봄', gate.dub_sync_fail({'subs': [dict(t0=0, t1=5, text='x')], 'sfx': [dict(t=3.3)]}), False)
case('더빙형 슬로 구간 뒤 컷(speed 0.5) 효과음 통과', gate.dub_sync_fail({'variation': {'subs': 'dub'}, 'subs': [dict(t0=0, t1=2, text='x'), dict(t0=2, t1=4, text='y')], 'sfx': [dict(t=2.0, file='s.mp3')], 'segments': [{'src': [0, 1], 'speed': 0.5}, {'src': [1, 3]}]}), False)
case('gate가 dub_sync_fail을 부름', 'add(dub_sync_fail(e))' in open(D + '/gate.py').read(), True)
# 12/09 포맷 O 끊고 한 방(docs/ref-juys/분석.md): 검은 카드 1.0~2.5초·사진 0.8~3.2초·정지 0.4~1.0초·흰 번쩍 0.15~0.4초
_O = lambda *segs, **k: {'type': 'O', 'segments': [dict(src=[0, 10])] + list(segs) + [dict(src=[20, 30])], **k}
case('포맷 O 끊기 없음', gate.break_fail(_O()), True)
case('포맷 O 끊기 없음 + 이유', gate.break_fail(_O(no_break='노래 교체·속마음 괄호형(50-7GIdLr3g)')), False)
case('검은 카드 0.6초(짧음)', gate.break_fail(_O(dict(src=[10, 10.6], card=True, subs=[[10, 10.6, 'x']]))), True)
case('검은 카드 글자 없음', gate.break_fail(_O(dict(src=[10, 11.5], card=True))), True)
case('검은 카드 1.5초 + 글자', gate.break_fail(_O(dict(src=[10, 11.5], card=True, subs=[[10, 11.5, 'x']]))), False)
case('사진 컷 4초(긺)', gate.break_fail(_O(dict(src=[10, 14], still='a.jpg'))), True)
case('사진 컷 2.4초', gate.break_fail(_O(dict(src=[10, 12.4], still='a.jpg'))), False)   # 12/10 사진 하한 2초(1.3초는 아래 husky 36 예로 실패)
case('흰 번쩍 1초(긺)', gate.break_fail(_O(dict(src=[10, 11], flash=1.0))), True)
case('정지 0.6초 + 번쩍 0.27', gate.break_fail(_O(dict(src=[10, 10.6], freeze=True, gray=True, flash=.27))), False)
case('포맷 O 50초(긺)', gate.break_fail({'type': 'O', 'segments': [dict(src=[0, 25]), dict(src=[25, 26.5], card=True, subs=[[25, 26.5, 'x']]), dict(src=[26.5, 50])]}), True)
case('O 아닌 편은 안 봄', gate.break_fail({'segments': [dict(src=[0, 5])]}), False)
case('gate가 break_fail을 부름', 'add(break_fail(e))' in open(D + '/gate.py').read(), True)
case('make_short가 card·still·freeze를 그림', all(k in open(gate.REPO + '/make_short.py').read() for k in ("seg.get('card')", "seg.get('still')", "seg.get('freeze')", "'card_spans'")), True)
# 12/11 포맷 R 정지+스포트 소개(똥꾸뇨옹 6편, docs/ref-ddongkkunyong/분석.md): 정지 1.0~1.5초·시작 0.8~2.5초·음악 끔·원 반지름 150~360·▲·분홍 상자·딤 0.33~0.47배
_SPm = lambda **k: [[1.3, 2.5, 'spot', 540, 900, 260, 300, True]] if not k else k['m']
_R = lambda frz=dict(), first=(0, 1.3), **k: dict({'type': 'R', 'bgm': 'a.mp3', 'segments': [dict(src=list(first)), dict(dict(src=[first[1], first[1] + 1.2], freeze=True, bgm_mute=True, marks=_SPm(), subs=[[1.3, 2.5, '*배고픈 늑대*', {'style': 'spotlabel'}]]), **frz), dict(src=[10, 30])]}, **k)
case('포맷 R 맞는 예(1.3초 시작·1.2초 정지)', gate.spot_fail(_R()), False)
case('포맷 R 맞는 편은 포맷 O로 안 봄', gate.break_fail(_R()), False)
case('포맷 R 정지 0.6초(짧음)', gate.spot_fail(_R(dict(src=[1.3, 1.9]))), True)
case('포맷 R 정지 2초(긺)', gate.spot_fail(_R(dict(src=[1.3, 3.3]))), True)
case('포맷 R 정지가 4초에 시작(늦음)', gate.spot_fail(_R(first=(0, 4))), True)
case('포맷 R spot인데 freeze 없음', gate.spot_fail(dict(_R(), segments=[dict(src=[0, 1.3]), dict(src=[1.3, 2.5], bgm_mute=True, marks=_SPm()), dict(src=[10, 30])])), True)
case('포맷 R 정지 동안 음악 안 끔', gate.spot_fail(_R(dict(bgm_mute=False))), True)
case('포맷 R ▲ 없음', gate.spot_fail(_R(dict(marks=[[1.3, 2.5, 'spot', 540, 900, 260, 300]]))), True)
case('포맷 R 원 반지름 500(화면 전체)', gate.spot_fail(_R(dict(marks=[[1.3, 2.5, 'spot', 540, 900, 500, 500, True]]))), True)
case('포맷 R 분홍 소개 상자 없음', gate.spot_fail(_R(dict(subs=[[1.3, 2.5, 'x']]))), True)
case('포맷 R 소개 상자가 원에서 400px 아래', gate.spot_fail(_R(dict(subs=[[1.3, 2.5, 'x', {'style': 'spotlabel', 'y': 1600}]]))), True)
case('포맷 R 정지 앞 구간이 다른 장면', gate.spot_fail(_R(first=(0, 1.3), segments=None) if False else dict(_R(), segments=[dict(src=[50, 51.3])] + _R()['segments'][1:])), True)
case('포맷 R 정지+스포트 두 번', gate.spot_fail(dict(_R(), segments=_R()['segments'][:2] + [dict(src=[2.5, 4]), dict(src=[4, 5.2], freeze=True, bgm_mute=True, marks=_SPm(), subs=[[4, 5, 'x', {'style': 'spotlabel'}]]), dict(src=[10, 30])])), True)
case('포맷 R 길이 40초(긺)', gate.spot_fail(dict(_R(), segments=_R()['segments'][:2] + [dict(src=[10, 48])])), True)
case('포맷 O 정지 1.2초는 여전히 실패(spot 없음)', gate.break_fail(_O(dict(src=[10, 11.2], freeze=True))), True)
case('gate가 spot_fail·spot_dim_fail을 부름', 'add(spot_fail(e))' in open(D + '/gate.py').read() and 'spot_dim_fail(v, E)' in open(D + '/gate.py').read(), True)
case('make_short spot 딤 0.41배(마스크 150)·▲·spotlabel', all(k in open(gate.REPO + '/make_short.py').read() for k in ("Image.new('L', (W, H), 150)", 'if tri:', "'spotlabel': dict(")), True)
def _spot_vid(k):   # 정지 직전 회색 120 → 정지 중 원 바깥만 k배
    p = f'{t}/spot{k}.mp4'
    a = np.full((1920, 1080), 120, np.uint8); yy, xx = np.mgrid[0:1920, 0:1080]
    b = a.copy(); b[((xx - 540) / 260) ** 2 + ((yy - 900) / 300) ** 2 > 1] = int(120 * k)
    raw = np.concatenate([np.repeat(a[None], 39, 0), np.repeat(b[None], 36, 0), np.repeat(a[None], 15, 0)])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', '1080x1920', '-r', '30', '-i', '-', '-pix_fmt', 'yuv420p', p], input=raw.tobytes())
    json.dump({'bgm_mute_spans': [[1.3, 2.5]]}, open(p[:-4] + '.cues.json', 'w')); return p
case('포맷 R 렌더 딤 0.41배 통과', gate.spot_dim_fail(_spot_vid(0.41), _R()), False)
case('포맷 R 렌더 딤 0.7배(옅음) 실패', bool(gate.spot_dim_fail(_spot_vid(0.7), _R())), True)
case('포맷 R 렌더 딤 0.15배(새까맘) 실패', bool(gate.spot_dim_fail(_spot_vid(0.15), _R())), True)

# 12/11 포맷 S 옛날 더빙 애니 + 낱말 쌓기(호떡구조대 enxcdZlpbhY 등 6편, docs/ref-hotteok/분석.md): 제목 2줄·10~26초·낱말 9자 이하 팔레트 색·비우기 사이 5개 이하·사진 끼우기 0.5~4.5초·음악 7~11dB 아래·펀치 앞 음악 끊기
import copy as _cp
_S0 = json.load(open(os.path.expanduser('~/programming/vibecoding/쇼츠/episodes/mwobom-dub-dooly-dog-cat-raccoon.json')))
def _S(**kw):
    e = _cp.deepcopy(_S0); e.update(kw); return e
case('포맷 S 예시 편 통과', gate.dubclip_fail(_S()), False)
case('포맷 S 아닌 편은 안 봄', gate.dubclip_fail({'layout': 'x'}), False)
case('포맷 S 제목 3줄', bool(gate.dubclip_fail(_S(title=['a', 'b', 'c']))), True)
case('포맷 S 낱말 10자(9자 넘음)', bool(gate.dubclip_fail(_S(words=_S0['words'][:-1] + [dict(_S0['words'][-1], text='가나다라마바사아자차')]))), True)
case('포맷 S 보라색 낱말(팔레트 밖)', bool(gate.dubclip_fail(_S(words=_S0['words'][:-1] + [dict(_S0['words'][-1], color='purple')]))), True)
case('포맷 S 음악 끊기 없음', bool(gate.dubclip_fail(_S(bgm_cuts=[]))), True)
case('포맷 S 음악 끊기가 마지막 낱말 뒤', bool(gate.dubclip_fail(_S(bgm_cuts=[[24.5, 25.3]]))), True)
case('포맷 S 음악이 대사보다 4dB 아래(너무 큼)', bool(gate.dubclip_fail(_S(bgm_under_db=4))), True)
case('포맷 S 사진 끼우기 없음', bool(gate.dubclip_fail(_S(inserts=[]))), True)
case('포맷 S 길이 30초(긺)', bool(gate.dubclip_fail(_S(src=[0, 30]))), True)
case('포맷 S 비우기 없이 낱말 6개 쌓임', bool(gate.dubclip_fail(_S(clears=[30]))), True)
case('포맷 S 배경음악 없음', bool(gate.dubclip_fail(_S(bgm=None))), True)
case('gate check가 dubclip_fail 부름', 'add(dubclip_fail(e))' in open(gate.__file__).read(), True)
# 12/09 사이트 수정 요청 검사(req_checks.py) — 사용자가 지적한 편은 떨어지고 고친 편은 붙어야 한다
import req_checks as RQ
_s = lambda **k: dict(dict(src=[0, 4]), **k)
_rk = lambda segs, **k: dict(dict(rank={'labels': ['a', 'b', 'c']}, segments=segs), **k)
case('iu20 00:18판 5위 6.4초', RQ.rank_len_fail(_rk([_s(rank=3, src=[0, 8]), _s(rank=2, src=[8, 16]), _s(rank=1, src=[16, 22.4])])), True)
case('순위당 8초', RQ.rank_len_fail(_rk([_s(rank=3, src=[0, 8]), _s(rank=2, src=[8, 16]), _s(rank=1, src=[16, 24])])), False)
_q = lambda a, b, r: _s(rank=r, src=[a, b], subs=[[a, b, '"말이 끊겨"']])
case('대사 편 iu20 01:34판 순위당 10초', RQ.rank_len_fail(_rk([_q(0, 5, 3), _q(5, 10, 3), _q(10, 20, 2), _q(20, 30, 1)])), True)
case('원본 3개인데 구간 출처 없음(cm6)', RQ.credit_switch_json_fail(dict(credit='Source: a, b, c', segments=[_s(), _s()])), True)
case('구간 출처에 +4 more', RQ.credit_switch_json_fail(dict(credit='Source: @a +4 more', segments=[_s(credit='Source: @a +4 more'), _s(credit='Source: @b')])), True)
case('구간마다 출처 하나(괄호 안 쉼표 허용)', RQ.credit_switch_json_fail(dict(credit='원본: @a 외 1명', segments=[_s(credit='원본: @a (틱톡, 20minutos)'), _s(credit='원본: @b')])), False)
case('지퍼 효과음 scratch_0(cm6)', RQ.sfx_fail(dict(segments=[_s(sfx=[['scratch_0', 1.0]])])), True)
case('이이익 효과음 refboing_0(cm1 49)', RQ.sfx_fail(dict(segments=[_s(sfx=[['refboing_0', 0.5]])])), True)
case('끝 웃음 refsnicker_0(cm1 49)', RQ.sfx_fail(dict(segments=[_s(sfx=[['refsnicker_0', 0]])])), True)
case('감동 편 팝 효과음(shelter)', RQ.sfx_fail(dict(name='mwobom-shelter-top5', title=['보호소', 'TOP5'], transition={'sfx': 'pop_0'}, segments=[_s()])), True)
case('감동 편 효과음 없음', RQ.sfx_fail(dict(name='mwobom-shelter-top5', segments=[_s()])), False)
case('rescue 첫머리 예고', RQ.preview_any_fail(dict(name='mwobom-rescue-top5', source='x', segments=[_s(src=[30, 32]), _s(src=[0, 10]), _s(src=[29, 35])]), 'mwobom-rescue-top5'), True)
case('예고 없음', RQ.preview_any_fail(dict(source='x', segments=[_s(src=[0, 5]), _s(src=[5, 10])]), 'mwobom-x'), False)
case('khaby 리액션 소재', RQ.topic_fail(dict(title=['x']), 'via21-kr-girls-khaby'), True)
case('jackass 소재', RQ.topic_fail(dict(title=['Jackass 보는 한국 여자들']), 'via20-x'), True)
case('보통 소재', RQ.topic_fail(dict(title=['고양이']), 'an-cat'), False)
case('nm 첫 내레이션 없음(nm22)', RQ.narr_intro_fail(dict(segs=[dict(a=0, b=3)]), 'nm22-x'), True)
case('nm 첫 내레이션 있음(nm23 고친 판)', RQ.narr_intro_fail(dict(segs=[dict(a=0, b=3, narr='핀란드에선 두 달', narr_at=.08)]), 'nm23-x'), False)
case('69 첫 내레이션 "샀다!"로 닫힘', RQ.narr_intro_fail(dict(segs=[dict(a=0, b=3, narr=['아빠가 찐빵 1개를 샀다!'], narr_at=.05)]), 'pm-market'), True)
case('69 고친 판 "당황했다는데?"', RQ.narr_intro_fail(dict(segs=[dict(a=0, b=3, narr=['아빠가 시장에서 당황했다는데?'], narr_at=.05)]), 'pm-market'), False)
case('실제↔선화 그림 1장(cm5)', RQ.copy_format_fail(dict(renderer='copy_chiangmai.py', segs=[dict(src=1), dict(img='a.png'), dict(src=2), dict(src=3), dict(src=4)])), True)
case('내레이션 마무리 없음(cm4)', RQ.copy_format_fail(dict(renderer='cm34_build.py', narr=[[0, 2, 'a'], [6, 8, 'b'], [11, 13, 'c']])), True)
case('내레이션 3줄+마무리', RQ.copy_format_fail(dict(renderer='cm34_build.py', narr=[[0, 2, 'a'], [6, 8, 'b'], [11, 13, 'c']], closing='끝')), False)
case('cm6 거절한 배경음악 qkthr', RQ.sfx_fail(dict(bgm='assets/bgm-qkthr.mp3', segments=[_s()])), True)
case('출처 줄 "원본 틱톡:a, b"(cm6) 읽음', bool(RQ.credit_hits([['원본 틱톡:moximoments, Keonrb', .8, 0, 0, 0, 0]])), True)
case('gate가 req_checks를 부름', 'req_checks.check(v' in open(D + '/gate.py').read(), True)
# 실제 화면(파일이 있을 때만): 판정에서 지적된 순간의 프레임을 Vision·YOLO로 보고 그 시각 순위 목록 자리와 겹치는지
_real = []   # mwobom-rescue-top5 7.2초도 12/10 다시 렌더돼 fixtures/cover로 옮김
# bts 15.2초·jp-baby 44.8초·mwobom-rescue 7.2초는 수정 세션이 다시 렌더해 지적 장면이 사라짐 → 그때 사이트 판의 실제 프레임과 실제 순위 목록 상자를 fixtures/cover에 고정(12/09)
_FX = D + '/fixtures/cover'
_fc = json.load(open(_FX + '/cases.json'))
_fh = cf.heads_all([_FX + '/' + x['frame'] for x in _fc.values()])
for n, x in _fc.items():
    hh = _fh.get(_FX + '/' + x['frame'], [])
    case(f'실제 화면 {n} {x["t"]}초 순위 목록이 머리를 덮음', any(cf.covers(x['on'], h) for h in hh), True)
    case(f'실제 화면 {n} {x["t"]}초 왼쪽 위 목록은 안 덮음', any(cf.covers(x['off'], h) for h in hh), False)
_real = [x for x in _real if os.path.exists(x[0]) and os.path.exists(x[1]) and os.path.exists(f'{gate.REPO}/episodes/{x[2]}.json')]
_fr = []
for v, c, n, s in _real:
    f = f'{t}/{n}_{s}.jpg'
    if subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(s), '-i', v, '-frames:v', '1', f]).returncode == 0: _fr.append((c, n, s, f))
_hs = cf.heads_all([f for *_, f in _fr]) if _fr else {}
for c, n, s, f in _fr:
    ov = [o for o in cf.legacy_overlays(json.load(open(c)), f'{gate.REPO}/episodes/{n}.json') if o['a'] <= s <= o['b']]
    case(f'실제 화면 {n} {s}초 순위 목록이 머리를 덮음', any(cf.covers(o['boxes'], h) for o in ov for h in _hs.get(f, [])), True)
# 12/09 cm-refmorgan "자막으로 왜 화면 대부분을 가리지 ???": 영상 한가운데 가로 전체 검은 자막 띠(영상 칸 약 15%)
_rng = np.random.default_rng(0)
import cv2 as _cv2
def _vid(n=8):   # 움직이는 영상(위 200px 검은 제목 칸, 아래 100px 검은 여백)
    a = np.zeros((n, 960, 540), np.uint8)
    for i in range(n): a[i, 200:860] = _cv2.resize(_rng.integers(0, 255, (33, 27)).astype(np.uint8), (540, 660), interpolation=_cv2.INTER_CUBIC)
    return a
_ok = _vid(); _band = _vid(); _band[:, 480:590, :] = 12; _card = _vid(); _card[:, 700:740, 150:390] = 245
_wall = _vid(); _wall[:, 200:500, :] = 240      # 영상 칸 위끝에 붙은 흰 벽(자연 배경) — 박스 아님
case('영상 한가운데 가로 전체 검은 자막 띠(cm-refmorgan)', gate.box_cover_fail('x', None, _band), True)
case('작은 댓글 카드 하나', gate.box_cover_fail('x', None, _card), False)
case('영상 위끝 흰 벽', gate.box_cover_fail('x', None, _wall), False)
case('박스 없는 영상', gate.box_cover_fail('x', None, _ok), False)
_nmep = {'renderer': 'scripts/build_newsmotion.py', 'segments': [{'kind': 'video'}, {'kind': 'graphic'}], 'out': {'segments': [[0, 3], [3, 12]]}}
case('포맷 Q 영상 구간 프레임만 고름(그래픽 카드 구간 뺌)', gate.newsmotion_video_idx(_nmep, 12.0, 24) == list(range(6)), True)
# 쇼츠 아래 UI 자리(유튜브 공식 안전 영역 아래 672px): OCR 결과(0~1, 아래가 0)를 1920px 화면 기준으로
_ours = ['저기요, 같이 하실래요?', '모건이다!!!']
case('우리 자막이 y 1700(아래 UI 자리)', bool(gate.ui_zone_hits([['저기요, 같이 하실래요?', .9, .2, 1 - 1730 / 1920, .6, 30 / 1920]], _ours)), True)
case('우리 자막이 y 1200(안전)', bool(gate.ui_zone_hits([['저기요, 같이 하실래요?', .9, .2, 1 - 1220 / 1920, .6, 30 / 1920]], _ours)), False)
case('원본에 박힌 영어 글이 아래 자리', bool(gate.ui_zone_hits([['Dude what is going on', .9, .2, 1 - 1700 / 1920, .6, 30 / 1920]], _ours)), False)
# 12/10 사이트 수정 요청 36~53(references/fix-requests-1210.md)
case('1.2초 장면(janmang 44 "최소 2초")', RQ.seg_min_fail(dict(segments=[_s(src=[0, 1.2]), _s(src=[1.2, 5])])), True)
case('장면 모두 2초 이상', RQ.seg_min_fail(dict(segments=[_s(src=[0, 2.1]), _s(src=[2.1, 5])])), False)
case('흰 번쩍 0.3초는 봐줌', RQ.seg_min_fail(dict(segments=[_s(src=[0, .3], flash=.27), _s(src=[1, 5])])), False)
case('아이돌 순위 TOP5(kp 40·47 "top3·4로")', RQ.rank_people_fail(_rk([_s(rank=r, src=[0, 12]) for r in (5, 4, 3, 2, 1)]), 'kp-en-x-top5'), True)
case('아이돌 순위 TOP4', RQ.rank_people_fail(_rk([_s(rank=r, src=[0, 12]) for r in (4, 3, 2, 1)]), 'kp-en-x-top4'), False)
case('춤 순위 8초(2x-dance 40 "춤 하나도안보여")', RQ.rank_people_fail(_rk([_s(rank=r, src=[0, 8]) for r in (3, 2, 1)], title=['2x speed dance']), 'kp-en-2x-dance-top3'), True)
case('춤 순위 11초', RQ.rank_people_fail(_rk([_s(rank=r, src=[0, 11]) for r in (3, 2, 1)], title=['2x speed dance']), 'kp-en-2x-dance-top3'), False)
case('춤 편 알아봄', RQ.is_dance({'title': ['BTS games']}, 'kp-en-bts-dance'), True)
case('AI 표시 원본(janmang 48 퍼그)', RQ.ai_source_fail(dict(segments=[_s(source='https://www.douyin.com/video/1 #AI生成 퍼그')], ai_check='봄')), True)
case('틱톡 원본인데 ai_check 없음', RQ.ai_source_fail(dict(source_urls={'a': 'https://www.tiktok.com/@a/video/1'}, segments=[_s()])), True)
case('틱톡 원본 + ai_check', RQ.ai_source_fail(dict(source_urls={'a': 'https://www.tiktok.com/@a/video/1'}, ai_check='올린 사람 다른 영상도 같은 개, 털·다리 움직임 정상', segments=[_s()])), False)
case('자막 Mom 근거 없음(husky 43 "남자목소린데")', RQ.who_word_fail(dict(segments=[_s(subs=[[0, 2, 'Mom: no treats']])])), True)
case('자막 Owner', RQ.who_word_fail(dict(segments=[_s(subs=[[0, 2, 'Owner: no treats']])])), False)
case('자막 Mom + who_check', RQ.who_word_fail(dict(who_check='원본 설명 "my mom"·여자 목소리', segments=[_s(subs=[[0, 2, 'Mom: no']])])), False)
case('웃음소리 laugh_2(husky 36 "웃는소리 극혐")', RQ.sfx_fail(dict(segments=[_s(sfx=[['laugh_2', 9.0, 'end']])])), True)
case('지퍼 비슷한 riser', RQ.sfx_fail(dict(segments=[_s(sfx=[['whoosh_riser', 1.0, 'x']])])), True)
case('딸깍 순위 전환은 됨', RQ.sfx_fail(dict(segments=[_s(sfx=[['dclick_0', 0, 'rank change']])])), False)
case('req_checks.check가 새 검사 5개를 부름', all(k in open(D + '/req_checks.py').read().split('def check(v, e, name)')[1] for k in ('seg_min_fail', 'rank_people_fail', 'people_cut_fail', 'ai_source_fail', 'who_word_fail')), True)
_t = lambda r, st=None, n=None: _s(rank=r, src=[0, 6], narr=n, subs=[[0, 2, 'ctx line', st]] * (1 if st else 0) + [[2, 4, '"you did what?"'], [4, 6, '"no way"']])
case('대사 순위에 상황 줄 없음(bp-roast 53)', RQ.context_fail(_rk([_t(3), _t(2), _t(1)])), True)
case('대사 순위마다 situ 한 줄', RQ.context_fail(_rk([_t(3, 'situ'), _t(2, 'situ'), _t(1, 'situ')])), False)
case('음식 순위 사진 없음(us-food 42)', RQ.food_photo_fail(_rk([_s(rank=r, src=[0, 8]) for r in (3, 2, 1)], title=['US food TOP3']), 'kp-en-us-food-top3'), True)
case('음식 순위 사진 있음', RQ.food_photo_fail(_rk([_s(rank=r, src=[0, 8], food_photo='a.jpg') for r in (3, 2, 1)], title=['US food TOP3']), 'kp-en-us-food-top3'), False)
case('사진 컷 1.3초(husky 36 "사진 너무 짧아")', gate.break_fail(_O(dict(src=[10, 11.3], still='a.png'))), True)
# ===== 12/10 검토 1차(skillopt-review1) — 고친 검사마다 틀린 예(막힘)·맞는 예(통과) =====
case('검토: 검은 글자 카드 1.2초는 seg_min 예외(BREAK_LEN 카드 1.0~2.5초가 봄)', RQ.seg_min_fail(dict(segments=[_s(src=[0, 1.2], card=True, subs=[[0, 1, 'x']]), _s(src=[1, 5])])), False)
case('검토: 카드 0.6초는 break_fail이 막음(기준 하나)', gate.break_fail(_O(dict(src=[10, 10.6], card=True, subs=[[10, 10.5, 'x']]))), True)
case('검토: 사진 1.5초는 seg_min이 막음', RQ.seg_min_fail(dict(segments=[_s(src=[0, 1.5], still='a.png'), _s(src=[1, 5])])), True)
case('검토: gate 설명에 사진 0.8초 기준이 남지 않음', '사진 0.8~3.2' in open(D + '/gate.py').read(), False)
case('검토: 형태·형사는 호칭 아님', RQ.who_word_fail(dict(segments=[_s(subs=[[0, 2, '형태가 이상해'], [2, 4, '형사가 왔다']])])), False)
case('검토: 언니네·오빠차 낱말 속은 호칭 아님', RQ.who_word_fail(dict(segments=[_s(subs=[[0, 2, '언니네 이발관 노래'], [2, 4, '오빠차 광고']])])), False)
case('검토: 우리가 붙인 "형이 왔다" 설명 자막은 막힘', RQ.who_word_fail(dict(segments=[_s(subs=[[0, 2, '형이 왔다']])])), True)
case('검토: 따옴표 받아쓴 대사 속 "Mom"은 원본 말이라 통과', RQ.who_word_fail(dict(segments=[_s(subs=[[0, 2, '"Mom, stop it!"']])])), False)
case('검토: 사전형 자막 {text} Mom도 읽음(전엔 거짓 통과)', RQ.who_word_fail(dict(segments=[_s(subs=[{'t': 0, 'text': 'Mom: no treats', 'style': 'say'}])])), True)
case('검토: 편 맨 위 subs 사전형도 읽음', RQ.who_word_fail(dict(segments=[_s()], subs=[{'a': 0, 'b': 2, 'text': 'Dad: sit'}])), True)
case('검토: 사전형 대사 편 talk_ep 인식', RQ.talk_ep(dict(segments=[_s(subs=[{'t': i, 'text': '"line %d"' % i} for i in range(5)])])), True)
case('검토: 사전형 상황 줄이 3초 뒤면 실패(전엔 0초로 봐 통과)', RQ.context_fail(_rk([_s(rank=r, src=[0, 6], subs=[{'t': 3.0, 'text': 'ctx', 'style': 'situ'}] + [{'t': i, 'text': '"x"'} for i in range(4)]) for r in (2, 1)])), True)
case('검토: 사전형 상황 줄 0.5초는 통과', RQ.context_fail(_rk([_s(rank=r, src=[0, 6], subs=[{'t': 0.5, 'text': 'ctx', 'style': 'situ'}] + [{'t': i, 'text': '"x"'} for i in range(4)]) for r in (2, 1)])), False)
case('검토: Pikachu·Sora Aoi는 AI 아님', RQ.ai_source_fail(dict(sources=[{'why': 'Pikachu costume dog'}, {'why': 'Sora Aoi fan meeting'}], ai_check='x', segments=[_s()])), False)
case('검토: 주소 /ai/는 AI 표시 아님', RQ.ai_source_fail(dict(source_urls={'a': 'https://example.com/ai/cat-video'}, segments=[_s()])), False)
case('검토: 크레딧 채널 이름 @ai_cats는 안 봄', RQ.ai_source_fail(dict(credit='@ai_cats', segments=[_s(credit='Source: @kling_family')])), False)
case('검토: 설명에 "Made with Sora 2"는 막힘', RQ.ai_source_fail(dict(source_meta={'desc': 'Made with Sora 2 lol'}, segments=[_s()])), True)
case('검토: 설명에 "pika labs"는 막힘', RQ.ai_source_fail(dict(segments=[_s(source_meta={'desc': 'made in pika labs'})])), True)
case('검토: great·seat은 음식 편 아님', RQ.food_photo_fail(_rk([_s(rank=r, src=[0, 8]) for r in (3, 2, 1)], title=['Great seat TOP3']), 'kp-en-seat-top3'), False)
case('검토: "Dogs that eat everything"은 음식 편 아님', RQ.food_photo_fail(_rk([_s(rank=r, src=[0, 8]) for r in (3, 2, 1)], title=['Dogs that eat everything TOP3']), 'an-en-dogs-top3'), False)
case('검토: 먹방 순위는 음식 편', RQ.food_photo_fail(_rk([_s(rank=r, src=[0, 8]) for r in (3, 2, 1)], title=['먹방 TOP3']), 'ak-mukbang-top3'), True)
case('검토: kp- 아닌 아이돌 편(제목 K-pop idols) TOP5 막힘', RQ.rank_people_fail(_rk([_s(rank=r, src=[0, 12]) for r in (5, 4, 3, 2, 1)], title=['K-pop idols vs puppies TOP5']), 'an-en-idol-pups-top5'), True)
case('검토: 채널 이름 Idol Unscripted TOP5 막힘', RQ.rank_people_fail(dict(_rk([_s(rank=r, src=[0, 12]) for r in (5, 4, 3, 2, 1)]), channel_name='Idol Unscripted'), 'x-top5'), True)
case('검토: 강아지 순위 TOP5는 사람 편 아님', RQ.rank_people_fail(_rk([_s(rank=r, src=[0, 12]) for r in (5, 4, 3, 2, 1)], title=['Puppies TOP5']), 'an-en-pups-top5'), False)
case('검토: draw_hit boing_0 읽음', RQ.sfx_fail(dict(draw_hit='boing_0@0.05', segments=[_s()])), True)
case('검토: 편 맨 위 sfx laugh 읽음', RQ.sfx_fail(dict(sfx=[['laugh_1', 3.0]], segments=[_s()])), True)
case('검토: 끝 카드 sfx giggle 읽음', RQ.sfx_fail(dict(end_card={'sfx': 'episodes/assets/sfx/giggle_0.mp3'}, segments=[_s()])), True)
case('검토: draw_hit vineboom은 됨', RQ.sfx_fail(dict(draw_hit='vineboom_0@0.05', segments=[_s()])), False)
import qa_short as _QA
# 12/11 자막 sway(참고 짭쌀떡 생각 글씨)
_sw = lambda **k: {'segments': [{'src': [0, 3], 'subs': [[0.2, 1.8, '(ㅎ ㅇ ?)', dict({'style': 'thought', 'anim': 'sway'}, **k)]]}]}
case('sway 기본값 통과', gate.anim_fail(_sw()), False)
case('sway 기울기 20° 너무 큼', bool(gate.anim_fail(_sw(amp=20))), True)
case('sway 0.5초 주기 너무 빠름(떨림)', bool(gate.anim_fail(_sw(period=0.5))), True)
case('생각 글씨(thought)에 wave 실패', bool(gate.anim_fail(_sw(anim='wave'))), True)
_wv = lambda **k: {'segments': [{'src': [0, 3], 'subs': [[0.3, 1.5, '오오옥~~~!!!!', dict({'style': 'blackline', 'anim': 'wave'}, **k)]]}]}
case('검은 상자 wave 기본값 통과(참고 짭쌀떡 폭 10·파장 176·10Hz)', gate.anim_fail(_wv()), False)
case('wave 셋째 상자 15Hz 통과', gate.anim_fail(_wv(hz=15)), False)
case('wave 폭 30px 너무 큼', bool(gate.anim_fail(_wv(amp=30))), True)
case('wave 파장 80px 너무 촘촘', bool(gate.anim_fail(_wv(wavelength=80))), True)
case('wave 초당 3번 너무 느림', bool(gate.anim_fail(_wv(hz=3))), True)
case('wave 4초 너무 오래', bool(gate.anim_fail({'segments': [{'subs': [[0, 4, 'x', {'style': 'blackline', 'anim': 'wave'}]]}]})), True)
case('모르는 anim bounce 실패', bool(gate.anim_fail(_wv(anim='bounce'))), True)
case('대사 상자(line)에 sway 실패', bool(gate.anim_fail(_sw(style='line'))), True)
case('sway 5초 너무 오래', bool(gate.anim_fail({'segments': [{'subs': [[0, 5, 'x', {'style': 'thought', 'anim': 'sway'}]]}]})), True)
case('gate check가 anim_fail 부름', 'add(anim_fail(e))' in open(gate.__file__).read(), True)
case('make_short에 sway 회전·thought 모양', all(k in open(os.path.expanduser('~/programming/vibecoding/쇼츠/make_short.py')).read() for k in ("st.get('anim') == 'sway'", "rotate=a=", "'thought': dict(", "st.get('anim') == 'wave'", "geq=r=")), True)
# 12/11 검은 화면 쿵형(둥근 지구볼 13프레임·짭쌀떡 19프레임 + bassdrop_0) vs 드럼 롤형
def _bk(fr, sfx='bassdrop_0', lag=0, slen=0.6):
    return {'type': 'black', 'sfx': sfx, 'gap_a': 5.0, 'gap_b': 5.0 + fr / 30, 'sfx_t': 5.0 + lag / 30, 'sfx_end': 5.0 + lag / 30 + slen}
case('쿵형 13프레임(둥근 지구볼)', _QA.thump_fail(_bk(13)), False)
case('쿵형 19프레임(짭쌀떡)', _QA.thump_fail(_bk(19)), False)
case('쿵형 23프레임은 틀림(드럼 롤형 길이)', bool(_QA.thump_fail(_bk(23))), True)
case('쿵형 8프레임 틀림', bool(_QA.thump_fail(_bk(8))), True)
case('쿵형 16프레임 틀림(13·19 사이)', bool(_QA.thump_fail(_bk(16))), True)
case('쿵이 4프레임 늦음', bool(_QA.thump_fail(_bk(13, lag=4))), True)
case('쿵이 검은 화면 반도 못 울림', bool(_QA.thump_fail(_bk(19, slen=0.2))), True)
case('bassdrop·boom·thud은 쿵, drumroll은 아님', [_QA.is_thump(s) for s in ('bassdrop_0', 'assets/sfx/boom_0_n.mp3', 'thud_1', 'drumroll_0', None)] == [True, True, True, False, False], True)
case('동물 순위 + 쿵형 검은 화면 통과', _QA.animal_black_fail({'genre': 'an', 'rank_starts': [0, 5], 'transitions': [_bk(13)]}), False)
case('동물 순위 + 드럼 롤 검은 화면 실패', _QA.animal_black_fail({'genre': 'an', 'rank_starts': [0, 5], 'transitions': [_bk(23, 'drumroll_0')]}), True)
case('동물 순위 + 소리 이름 없는 옛 cues 실패', _QA.animal_black_fail({'genre': 'an', 'rank_starts': [0, 5], 'transitions': [{k: v for k, v in _bk(13).items() if k != 'sfx'}]}), True)
case('make_short가 검은 화면 전환 소리 이름을 cues에 남김', "'type': 'black', 'sfx': tr.get('sfx'" in open(os.path.expanduser('~/programming/vibecoding/쇼츠/make_short.py')).read(), True)
case('검토: qa_short 화면사건 표에 boing·scratch·laugh 추천 없음', any(k in snd for _, sn in _QA.FIT for snd in sn for k in ('boing', 'scratch', 'laugh', 'giggle', 'zip')), False)
case('검토: SKILL·our-format에 보잉 추천 없음', any('보잉' in open(p).read() for p in (D + '/../SKILL.md', D + '/../references/our-format.md')), False)
case('검토 35: 끝 카드 원본 끝 검사 nm22 형식 없음', RQ.src_end_fail({'renderer': 'copy_gukppong_nm1.py', 'segs': [{'a': 0, 'b': 5}]}, 'nm22-x'), True)
case('검토 41: 원본 뒤 확인 기록 없음(husky)', RQ.src_end_fail({'renderer': 'copy_chiangmai.py', 'segments': [_s(src=[0, 14.8])]}, 'an-en-husky-x'), True)
case('검토 41: 원본 30초인데 뒤 설명 한 글자', RQ.src_end_fail({'renderer': 'copy_chiangmai.py', 'src_end_check': {'src_dur': 30, 'used_to': 15, 'after': '없음'}}, 'cm9-x'), True)
case('검토 41: 원본 끝까지 훑은 기록 있음', RQ.src_end_fail({'renderer': 'copy_chiangmai.py', 'src_end_check': {'src_dur': 30, 'used_to': 15, 'after': '15초 뒤는 주인이 계산하고 나가는 장면뿐, 웃긴 반응 없음'}}, 'cm9-x'), False)
case('검토: 순위 편 아닌 일반 편은 src_end 안 봄', RQ.src_end_fail({'renderer': 'make_short.py'}, 'kp-en-x'), False)

# ── 12/10 skillopt 재발 방지: 지적받은 옛 JSON(fixtures/old_eps/<번호>-<편>.json)이 그 지적의 검사에 걸리는가(옛 판 실패 증명)
import glob as _gl
_FX = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'old_eps')
def _old(no):
    p = _gl.glob(os.path.join(_FX, f'{no}-*.json'))[0]
    return json.load(open(p)), os.path.basename(p)[len(str(no)) + 1:-5]
_JF = {'copy_format': RQ.copy_format_fail, 'narr_intro': RQ.narr_intro_fail, 'topic': RQ.topic_fail, 'rank_people': RQ.rank_people_fail, 'context': RQ.context_fail,
       'food_photo': RQ.food_photo_fail, 'src_end': RQ.src_end_fail, 'key_moment': RQ.key_moment_fail, 'bgm_want': RQ.bgm_want_fail, 'preview': RQ.preview_any_fail,
       'bgm': gate.bgm_fail}
_J1 = {'sfx': lambda e: RQ.sfx_fail(e, {}), 'seg_min': RQ.seg_min_fail, 'rank_len': RQ.rank_len_fail, 'credit_json': RQ.credit_switch_json_fail, 'ai_source': RQ.ai_source_fail,
       'who_word': RQ.who_word_fail, 'rank_preview': gate.rank_preview_fail}
_OLD_MAP = [(5, 'copy_format'), (18, 'copy_format'), (8, 'sfx'), (9, 'src_end'), (10, 'narr_intro'), (13, 'credit_json'), (14, 'key_moment'), (16, 'rank_len'),
            (17, 'bgm'), (17, 'bgm_want'), (45, 'bgm_want'), (46, 'bgm_want'), (19, 'rank_preview'), (20, 'key_moment'), (20, 'context'), (21, 'seg_min'), (21, 'rank_people'), (24, 'rank_people'), (25, 'bgm'), (25, 'sfx'),
            (27, 'rank_preview'), (30, 'credit_json'), (31, 'credit_json'), (35, 'src_end'), (36, 'sfx'), (36, 'seg_min'), (37, 'seg_min'), (38, 'seg_min'),
            (39, 'rank_people'), (39, 'context'), (40, 'rank_people'), (40, 'seg_min'), (41, 'src_end'), (42, 'food_photo'), (43, 'who_word'), (44, 'seg_min'), (47, 'rank_people'),
            (47, 'who_word'), (47, 'context'), (48, 'ai_source'), (49, 'sfx'), (50, 'key_moment'), (53, 'seg_min'), (53, 'context')]
_tmpM = moments.MOM; moments.MOM = moments.ROOT / 'moments.csv'   # 옛 판 순간 기록은 실제 장부로(읽기만)
for _no, _ck in _OLD_MAP:
    _e, _nm = _old(_no)
    _f = _JF.get(_ck)
    _r = _f(_e, _nm) if _f else _J1[_ck](_e)
    case(f'옛 판 {_no} {_nm}: {_ck} 실패', bool(_r), True)
case('12 via21 khaby 이름: 금지 소재', bool(RQ.topic_fail({}, 'via21-kr-girls-khaby')), True)
case('15 via20 jackass 이름: 금지 소재', bool(RQ.topic_fail({}, 'via20-kr-girls-jackass')), True)
case('17 cm6 Buttercup(Jack Stauber) 통과', RQ.bgm_want_fail({'bgm': 'assets/bgm-buttercup.mp3'}, 'cm6-result-first-fails'), False)
case('17 cm6 Scheming Weasel 실패', bool(RQ.bgm_want_fail({'bgm': 'assets/bgm-scheming-weasel.mp3'}, 'cm6-result-first-fails')), True)
case('46 mwobom-rescue 배경음악 없음 통과', bool(RQ.bgm_want_fail({'bgm': None}, 'mwobom-rescue-top5')), False)
import req_checks as _RQ2
case('규칙 영상 칸 고정: 옛 판 9 nm22 구간별 video_h 실패', bool(_RQ2.frame_size_fail(json.load(open(os.path.join(_FX, '9-nm22-european-friends-seoul-driverless-night-bus.json'))))), True)
case('규칙 영상 칸 고정: 옛 판 35 nm22 실패', bool(_RQ2.frame_size_fail(json.load(open(os.path.join(_FX, '35-nm22-european-friends-seoul-driverless-night-bus.json'))))), True)
case('규칙 영상 칸 고정: 한 칸이면 통과', bool(_RQ2.frame_size_fail({'video_h': 900, 'segs': [{'a': 0, 'b': 3, 'crop': {'x_center': 700}}, {'a': 5, 'b': 8, 'crop': {'x_center': 1100}}]})), False)
case('규칙 영상 칸 고정: 그림 카드 구간은 빼고 봄', bool(_RQ2.frame_size_fail({'segments': [{'src': [0, 3]}, {'type': 'draw', 'dur': 2, 'view': 1.0}, {'src': [5, 8]}]})), False)
case('규칙 영상 칸 고정: make_short view 구간마다 다르면 실패', bool(_RQ2.frame_size_fail({'segments': [{'src': [0, 3], 'view': 1.0}, {'src': [5, 8]}]})), True)

# 12/11 참고 알러지원숭이 sRIdViB-W4o 계단 자막·밈 컷(stair_fail)
_W = {'x0': 119, 'x1': 957, 'y1': 1778, 'radius': 64}
_G = [{'lines': [[1.7, '그냥'], [2.6, '오늘 점심이'], [3.2, '없다고요']], 'end': 4.6, 'color': [70, 215, 255]},
      {'lines': [[5.2, '음'], [5.8, '부모님이시니까']], 'end': 6.9, 'color': [250, 100, 200]}]
_I = [{'a': 5.2, 'b': 8.3, 'file': 'owl.mp4', 'word': '부모님이시니까', 'why': '부모 책임 떠넘김에 부엉이 멀뚱'}]
case('계단: 참고대로 2묶음·색 바뀜·밈 컷 3.1초는 통과', _RQ2.stair_fail({'window': _W, 'stairs': _G, 'inserts': _I}), False)
case('계단: 둥근 칸 없이 쓰면 실패', bool(_RQ2.stair_fail({'stairs': _G})), True)
case('계단: 한 줄짜리 묶음은 실패(계단이 아님)', bool(_RQ2.stair_fail({'window': _W, 'stairs': [{'lines': [[1, '안녕']], 'end': 2}]})), True)
case('계단: 이어진 두 묶음 같은 색은 실패', bool(_RQ2.stair_fail({'window': _W, 'stairs': [dict(_G[0]), dict(_G[1], color=[70, 215, 255])]})), True)
case('계단: 묶음 시간 겹치면 실패', bool(_RQ2.stair_fail({'window': _W, 'stairs': [dict(_G[0], end=6.0), _G[1]]})), True)
case('계단: 밈 컷 6초는 실패(참고 1~4초)', bool(_RQ2.stair_fail({'window': _W, 'stairs': _G, 'inserts': [dict(_I[0], b=11.2)]})), True)
case('계단: 말과 상관없는 밈 컷은 실패', bool(_RQ2.stair_fail({'window': _W, 'stairs': _G, 'inserts': [dict(_I[0], word='고릴라')]})), True)
case('req_checks.check가 stair_fail을 부름', 'stair_fail(e)' in open(D + '/req_checks.py').read().split('def check(v, e, name)')[1], True)

import mix_check as _MC
_td = tempfile.mkdtemp()
for _nm in ('mwobom-rescue-top5', 'mwobom-other-top5'):
    _v = os.path.join(_td, _nm + '.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', '-t', '3', _v])
    json.dump({'duration': 3.0, 'source_music_ratio': 0.0, 'ratio_rule': _MC.RULE, 'bgm_off': '사용자 지시'}, open(_v + '.mix.json', 'w'))
    case(f'46 mix_check: {_nm} 배경음악 끔·원본 음악 0%', bool(_MC.check(_v, _v + '.mix.json')), _nm != 'mwobom-rescue-top5')
case('46 mwobom-rescue 감동곡 다시 넣으면 실패', bool(RQ.bgm_want_fail({'bgm': 'assets/bgm-before-spring-ends.mp3'}, 'mwobom-rescue-top5')), True)
case('17 다른 편은 지정곡 검사 안 함', RQ.bgm_want_fail({'bgm': 'assets/bgm-scheming-weasel.mp3'}, 'cm5-x'), False)
_e50, _ = _old(50)
_sk = dict(_e50, moment_skip={'11-27': '변장 소개 장면은 원본에서 자막 없이 9초 정적이라 뺌'})
case('50 key_moment: moment_skip 근거 있으면 통과', RQ.key_moment_fail(_sk, 'kp-en-undercover-dance'), False)
case('50 key_moment: 근거 8자 미만 실패', bool(RQ.key_moment_fail(dict(_e50, moment_skip={'11-27': '안씀'}), 'kp-en-undercover-dance')), True)
moments.MOM = _tmpM
# 12/11 순위 전환 소리 참고 근거: 사이트에서 사용자가 직접 고른 소리만 예외(fix_fast.py → transition.sfx_user_pick)
_tx = dict(type='cut', cut=8.4, sfx_t=8.37, sfx='dclick_1')
case('전환 소리 ref 없으면 실패', bool(_QA.trans_ref_fail(dict(_tx), [0, 8])), True)
case('전환 소리 참고 ref 있으면 통과', _QA.trans_ref_fail(dict(_tx, ref='jYnfMDZ-bxU.mp4@45.00'), [0, 8]), False)
case('전환 소리 user_pick = 지금 소리면 통과', _QA.trans_ref_fail(dict(_tx, ref='user_pick: 12/11 사용자 고름', user_pick='dclick_1'), [0, 8]), False)
case('전환 소리 user_pick인데 고른 소리와 다르면 실패', bool(_QA.trans_ref_fail(dict(_tx, ref='user_pick: 12/11 사용자 고름', user_pick='pop_0'), [0, 8])), True)
case('전환 소리 user_pick 글만 있고 고른 기록 없으면 실패', bool(_QA.trans_ref_fail(dict(_tx, ref='user_pick: 아무 말'), [0, 8])), True)
case('순위 편 아니면 전환 ref 검사 안 함', _QA.trans_ref_fail(dict(_tx), []), False)
# 12/11 드림필름 B7Zy5fF0pOE: 원곡 ただ声一つ 80.85초부터 → 보컬 입장(원곡 93.4초)이 상자 빼는 순간 12.55초
_VP = {'s.mp3': {'vocal_in': [8.2, 93.4, 120.0], 'vocal_kind': 'vocal', 'dur': 161.6}, 'n.mp3': {}}
_VE = lambda **k: dict(dict(bgm='assets/s.mp3'), **k)
case('보컬 맞춤: 펀치 12.55에 곡 80.85초부터(드림필름)', gate.bgm_vocal_fail(_VE(vocal_at=12.55, bgm_start=80.85), 15.7, _VP), False)
case('보컬 맞춤: 곡 80초부터면 보컬이 13.4초(0.85초 늦음)', bool(gate.bgm_vocal_fail(_VE(vocal_at=12.55, bgm_start=80.0), 15.7, _VP)), True)
case('보컬 맞춤: 곡 0초부터 그냥 깔면 실패', bool(gate.bgm_vocal_fail(_VE(vocal_at=12.55, bgm_start=0), 15.7, _VP)), True)
case('보컬 맞춤: bgm_start 없으면 make_short처럼 거꾸로 잡아 통과', gate.bgm_vocal_fail(_VE(arc={'기': [0, 3, 'aaaa'], '승': [3, 12, 'aaaa'], '전': [12.55, 14, 'aaaa'], '결': [14, 15.7, 'aaaa']}), 15.7, _VP), False)
case('보컬 맞춤: 곡 보컬 시작 안 잰 곡', bool(gate.bgm_vocal_fail(dict(bgm='assets/n.mp3', vocal_at=3), 15.7, _VP)), True)
case('보컬 맞춤: 펀치 없는 편은 안 봄', gate.bgm_vocal_fail(_VE(bgm_start=0), 15.7, _VP), False)
case('보컬 맞춤: vocal_skip 이유 있으면 통과', gate.bgm_vocal_fail(_VE(vocal_at=12.55, bgm_start=0, vocal_skip='원본 소리 위주라 곡 보컬이 대사를 가림'), 15.7, _VP), False)
# 12/12 목소리 비교판: 원래 편과 같은 곡이어도 통과, voice_dir 없이 voice_compare_of만 적으면 그대로 막음
_vc = {'bgm': 'assets/bgm-carefree.mp3', 'bgm_why': 'x', 'voice_dir': 'assets/voice-elevenlabs/travel-flight-sleep-items', 'voice_compare_of': 'travel-flight-sleep-items'}
case('목소리 비교판은 원래 편과 같은 곡 허용', 'travel-flight-sleep-items.json' in str(gate.bgm_fail(_vc, 'travel-flight-sleep-items-el')), False)
case('voice_dir 없이 voice_compare_of만 적으면 원래 편과 같은 곡 막음', 'travel-flight-sleep-items.json' in str(gate.bgm_fail({k: v for k, v in _vc.items() if k != 'voice_dir'}, 'travel-flight-sleep-items-el')), True)
import mix_check as _MCV
case('vocal_plan: 펀치보다 늦은 첫 입장 93.4 → 80.85', _MCV.vocal_plan({'vocal_at': 12.55}, _VP['s.mp3'], 15.7)['start'] != 80.85, False)
print('시험', '실패: ' + ', '.join(bad) if bad else '전부 통과'); sys.exit(bool(bad))

