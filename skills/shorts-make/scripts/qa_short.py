#!/usr/bin/env python3
"""완성 쇼츠 자동 검사: 세로 가운데 배치, 자막, 효과음.

쓰는 법: python3 qa_short.py <완성.mp4> [--sheet 자막장면.jpg]
- make_short.py가 남긴 <완성>.cues.json(효과음·자막·내레이션 시각)을 같이 읽는다.
- 실패 항목이 하나라도 있으면 종료 코드 1. 경고는 사람이(Claude가) 장면 모음을 보고 판단한다.

효과음 검사 근거(사용자 교정 12/01 "효과음이 뜬금없이 들어간다", 12/02 "해당 화면에 어울리는지"):
- 효과음은 화면 사건(컷, 큰 움직임) 또는 말(자막·내레이션 시작)에 붙어야 한다 → 둘 다 없으면 실패.
- 앞 무음 60ms·첫 0.8초 효과음 금지·30초 안 반복·효과음 밀도는 오픈소스 스킬 숫자라 참고 채널 근거가 없다 → 경고로만 남긴다(12/02 감사).
"""
import json
import os
import re
import subprocess
import sys

import numpy as np

FPS = 10
GW, GH = 72, 128  # 움직임 측정용 축소 크기



THUMP = ('bassdrop', 'boom', 'thud', 'impact')  # 12/11 검은 화면 쿵형 소리(드럼 롤형과 다른 변형)


def is_thump(sfx):
    return any(os.path.basename(str(sfx or '')).startswith(k) for k in THUMP)


def animal_black_fail(c):
    """동물 순위 검은 화면은 쿵형만 된다. 드럼 롤형(또는 소리 이름 없는 옛 cues)은 실패(12/11)."""
    return bool(c.get('genre') == 'an' and c.get('rank_starts')
                and any(x['type'] == 'black' and not is_thump(x.get('sfx')) for x in c.get('transitions', [])))


def thump_fail(x):
    """쿵형 검은 화면(12/11 사용자 '참고 하나 더' N0Mr2gDWCgI·'이것도 학습해' GJI0WFQ1Epw, 동물 순위 두 채널 8곳 실측).
    둥근 지구볼 5.03·10.30·14.77·22.13초 = 13프레임 ×4, 짭쌀떡 3.63·15.87·24.25·27.25초 = 19프레임 ×4.
    소리는 검은 화면 첫 프레임에 저음 쿵(bassdrop_0과 멜 상관 0.85~0.96)이 나고 검은 화면 길이만큼 울린다(0.45초·0.61초)."""
    out = []
    gl = (x['gap_b'] - x['gap_a']) * 30
    if not (11 <= gl <= 15 or 17 <= gl <= 21):
        out.append(f"검은 화면(쿵형) @{x['gap_a']:.2f}s: {gl:.1f}프레임(참고 13프레임 또는 19프레임 ±2)")
    if abs(x['sfx_t'] - x['gap_a']) > 2 / 30 + 1e-6:
        out.append(f"쿵 @{x['gap_a']:.2f}s: 검은 화면 시작과 {(x['sfx_t'] - x['gap_a']) * 30:+.1f}프레임 어긋남(±2프레임 안이어야 함)")
    elif x.get('sfx_end') is not None and (x['sfx_end'] - x['sfx_t']) < 0.6 * (x['gap_b'] - x['gap_a']):
        out.append(f"쿵 @{x['gap_a']:.2f}s: 소리 {x['sfx_end'] - x['sfx_t']:.2f}초가 검은 화면 {x['gap_b'] - x['gap_a']:.2f}초의 60%도 못 울림(참고는 끝까지)")
    return out

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def gray_frames(mp4):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-vf', f'fps={FPS},scale={GW}:{GH},format=gray',
                        '-f', 'rawvideo', '-'], capture_output=True)
    a = np.frombuffer(r.stdout, np.uint8)
    return a[: len(a) // (GW * GH) * GW * GH].reshape(-1, GH, GW).astype(np.int16)


def full_frames(mp4, step=1.0):
    """세로 배치 검사용: 1초마다 원래 크기 회색 프레임."""
    w, h = 270, 480
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-vf', f'fps={1/step},scale={w}:{h},format=gray',
                        '-f', 'rawvideo', '-'], capture_output=True)
    a = np.frombuffer(r.stdout, np.uint8)
    return a[: len(a) // (w * h) * w * h].reshape(-1, h, w)


def leading_silence(f, thr_db=-40):
    r = run(['ffmpeg', '-v', 'info', '-i', f, '-af', f'silencedetect=n={thr_db}dB:d=0.02', '-f', 'null', '-'])
    m = re.search(r'silence_start: (-?[\d.]+)\n.*?silence_end: ([\d.]+)', r.stderr, re.S)
    if m and float(m.group(1)) <= 0.01:
        return float(m.group(2))
    return 0.0


# 화면 사건 → 어울리는 소리 가족 (사용자 12/01 "해당 화면에 해당 효과음이 어울리는지를 봐야지")
# 사건 낱말이 하나라도 들어 있으면 그 줄의 소리만 허용한다. 표에 없는 사건이면 실패(새 줄을 근거와 함께 추가).
FIT = [
    # thud_ref: 돼지감자 컷 '퍽' 타격음(docs/ref-dwaejigamja/분석.md 4절, 효과음 83%가 컷 자리). ref_sfx_match로 BLcnQ3D0qyY@3.517과 맞춘 소리(12/02 매일 학습)
    (('rank', 'transition', 'next clip', 'scene change', '전환', '순위'), ('whoosh', 'pop', 'drumroll', 'dclick', 'thud_ref')),
    # 12/10 49 "이이이익 지퍼올리는소리"·8 "지퍼지지직": boing·scratch·휘파람(치솟는 소리)·웃음은 표에서 뺀다. 넘어짐·떨어짐은 참고 영상 타격음(돼지감자 thud_ref, 치앙마이 vineboom)
    (('fall', 'trip', 'crash', 'bump', 'hit', 'slip', '넘어', '부딪', '충돌'), ('thud_ref', 'vineboom', 'impact')),
    (('eat', 'bite', 'chew', 'swallow', 'munch', '먹', '씹', '삼키'), ('chomp', 'crunch', 'gulp', 'nom')),
    (('reveal', 'realize', 'answer', 'punchline', 'twist', '반전', '깨달', '정답'), ('ding', 'sparkle')),
    (('laugh', 'giggle', '웃음', '웃'), ()),   # 12/10 36 "웃는소리 극혐": 웃는 장면엔 효과음 없이 원본 웃음 그대로
    (('appear', 'pop up', 'enter', 'shows up', '등장', '나타'), ('pop', 'sparkle', 'whoosh')),
    (('jump', 'rise', 'fly up', 'lift', '점프', '올라'), ('whoosh',)),
    (('drop', 'fail', 'sink', 'sad', '떨어', '실패', '좌절'), ('thud_ref', 'vineboom')),
    (('freeze', 'awkward', 'silence', '정적', '어색'), ('vineboom',)),
    # 고개를 휙 돌리기·몸 돌리기는 빠른 움직임 = 바람 소리(만화 관례). 12/02 시바 거부 편
    (('whip', 'spin', 'swing', '휙', '홱'), ('whoosh',)),
]


def trans_ref_fail(x, rank):
    """순위 전환 컷 소리의 참고 근거(transition.ref). 12/02 사용자 "참고할 만한 영상들의 효과음을 쓰는 게 맞지".
    예외는 사용자가 고르기 사이트 '전환 효과음 바꾸기'에서 직접 고른 소리뿐(12/11, fix_fast.py): ref가 'user_pick'으로 시작하고
    cues의 user_pick(= 편 transition.sfx_user_pick)이 지금 소리와 같을 때. 이름만 'user_pick'이고 고른 소리와 다르면 실패."""
    if not rank:
        return None
    ref = str(x.get('ref') or '').strip()
    if not ref:
        return f"전환 소리 @{x['cut']:.2f}s: 어느 참고 영상 소리인지 없음 → transition.ref에 참고영상@시각 적기(scripts/ref_sfx_match.py로 찾기)"
    if ref.startswith('user_pick') and (not x.get('user_pick') or x.get('user_pick') != x.get('sfx')):
        return f"전환 소리 @{x['cut']:.2f}s: ref가 user_pick인데 사용자가 고른 소리({x.get('user_pick')})와 지금 소리({x.get('sfx')})가 다름"
    return None


def fits_event(stem, event):
    ev = event.lower()
    rows = [snds for keys, snds in FIT if any(k in ev for k in keys)]
    if not rows:
        return None
    return any(stem in snds for snds in rows)


def main():
    mp4 = sys.argv[1]
    sheet = sys.argv[sys.argv.index('--sheet') + 1] if '--sheet' in sys.argv else os.path.splitext(mp4)[0] + '.subs.jpg'
    cues_p = os.path.splitext(mp4)[0] + '.cues.json'
    if not os.path.exists(cues_p):
        print(f'실패: {cues_p} 없음 — 최신 make_short.py로 다시 렌더해야 검사할 수 있다')
        sys.exit(1)
    c = json.load(open(cues_p))
    H = c['H']
    fails, warns, oks = [], [], []

    # ── 1) 세로 가운데 배치 ─────────────────────────────
    fr = full_frames(mp4)
    # 바탕색은 네 귀퉁이 중간값(검정 기본, 12/05 흰 바탕 틀 page=white도 잰다)
    bgv = np.median(np.concatenate([fr[:, :4, :4].ravel(), fr[:, :4, -4:].ravel(), fr[:, -4:, :4].ravel(), fr[:, -4:, -4:].ravel()]))
    rows = (np.abs(fr.astype(int) - int(bgv)) > 18).mean(axis=2) > 0.02  # 줄마다 바탕색과 다른 칸이 2% 넘으면 내용 있음
    tops, bots = [], []
    for rw in rows:
        idx = np.where(rw)[0]
        if len(idx):
            tops.append(idx[0])
            bots.append(idx[-1])
    if tops:
        sc = H / fr.shape[1]
        top = np.percentile(tops, 10) * sc
        bot = H - np.percentile(bots, 90) * sc
        diff = abs(top - bot)
        msg = f'세로 배치: 위 여백 {top:.0f}px, 아래 여백 {bot:.0f}px'
        # 묶음은 가운데보다 위(12/01 사용자 "가운데보다 좀 더 위"): 위 여백이 아래 여백의 20~70%
        if c.get('layout') == 'stack':
            ok = bot > 0 and 0.2 <= top / bot <= 0.7
            (oks if ok else fails).append(msg + (' — 가운데보다 위' if ok else ' — 위 여백이 아래 여백의 20~70%여야 함'))
        else:
            (fails if diff > H * 0.06 else oks).append(msg + f', 차이 {diff:.0f}px')

    # ── 2) 자막 ─────────────────────────────────────────
    subs = sorted(c['subs'], key=lambda s: s['a'])
    words = set(w.strip().lower() for w in open('/usr/share/dict/words'))
    # 맥 기본 사전(1934년판 웹스터)에 없는 현대 일상어. 오탐이 나오면 여기에 더한다.
    words |= {'anymore', 'okay', 'ok', 'lol', 'gonna', 'wanna', 'gotta', 'kpop', 'idol', 'idols', 'vlog', 'selfie', 'emoji', 'online', 'email', 'livestream', 'fanchant', 'comeback', 'maknae', 'bias', 'oops', 'omg', 'yeah', 'nope', 'hmm'}
    # 동물 순위 자막(12/01 사용자 "저 채널 영상 10개 볼때 자막 안봤어? 다시봐"): 참고 채널 10편은
    # 이야기 설명 한 줄(narr·narry)이 1~2초마다 바뀌며 영상 내내 깔리고, 속마음(think)·효과(hit 등)는 그 위에 작게 얹힌다
    if c.get('layout') == 'rankfull' and c['genre'] == 'an' and subs:
        narr = [s for s in subs if s.get('style') in ('narr', 'narry')]
        for s in subs:
            if not s.get('style'):
                fails.append(f"동물 자막에 style이 없음: '{s['text']}' — narr·narry·think·hit·sound 중 하나")
            elif s['style'] in ('narr', 'narry'):
                if len(s['text'].split()) > 8:
                    # 근거 문서 없는 숫자라 실패가 아닌 경고(12/02 감사): 설명 줄 8단어
                    warns.append(f"설명 자막이 8단어 넘음: '{s['text']}' — 한 줄로 짧게")
            elif len(s['text'].split()) > 3:
                # 근거 문서 없는 숫자라 실패가 아닌 경고(12/02 감사): think·hit 3단어
                warns.append(f"{s['style']} 자막이 3단어 넘음: '{s['text']}' — 이야기는 narr로")
        cover = sum(s['b'] - s['a'] for s in narr) / max(c['total'], 1)
        # 60%는 참고 10편 장면표 눈대중(문서 근거 없음) → 경고
        (oks if cover >= 0.6 else warns).append(f'설명 자막(narr)이 깔린 비율 {cover:.0%}' + ('' if cover >= 0.6 else ' — 참고 채널은 거의 끝까지 이야기 자막이 깔림(60% 이상)'))
        gaps = [(a['b'], b['a']) for a, b in zip(sorted(narr, key=lambda s: s['a']), sorted(narr, key=lambda s: s['a'])[1:]) if b['a'] - a['b'] > 2.5]
        if gaps:
            warns.append(f'설명 자막이 2.5초 넘게 비는 곳 {len(gaps)}군데: ' + ', '.join(f'{a:.1f}~{b:.1f}s' for a, b in gaps[:4]))
        if narr and not any(s['style'] == 'narry' for s in narr):
            warns.append('노란 웃음 포인트(narry) 줄이 없음 — 구간 끝 펀치라인을 노랗게')
    for i, s in enumerate(subs):
        d = s['b'] - s['a']
        txt = s['text']
        if s['b'] > c['total'] + 0.05:
            fails.append(f"자막이 영상 끝을 넘음: '{txt}' ({s['b']:.1f}s > {c['total']:.1f}s)")
        if d < 0.6:
            warns.append(f"자막 너무 짧음 {d:.2f}s: '{txt}'")
        if len(txt) / max(d, 0.01) > 26:
            warns.append(f"자막 읽기 빠름 {len(txt) / d:.0f}자/초: '{txt}'")
        for t in subs[i + 1:]:
            if t['a'] >= s['b'] - 0.05:
                break
            # 화자 괄호(who)는 대사 박스 바로 위 85px에 붙는 짝이다(포맷 A-연예인). 12/02 subs.jpg로 안 겹침 확인
            pair = {s.get('style'), t.get('style')}
            if 'who' in pair and pair & {'line', 'redbox'}:
                w, o = (s, t) if s.get('style') == 'who' else (t, s)
                if 60 <= o['y'] - w['y'] < 110:
                    continue
            if abs(t['y'] - s['y']) < 110 and not (s.get('x') and t.get('x') and abs(s['x'] - t['x']) > 320):
                fails.append(f"자막 두 개가 같은 자리에 겹침: '{txt}' / '{t['text']}' @{t['a']:.1f}s")
        if re.search(r'\b(the|a|an|of|to|and)\s*$', txt, re.I):
            warns.append(f"자막이 관사·접속사로 끝남(줄 나누기 이상): '{txt}'")
        if re.search(r'[A-Za-z]{3}', txt):
            odd = [w for w in re.findall(r"[A-Za-z']+", txt)
                   if len(w) > 3 and w.lower().strip("'") not in words and not w[0].isupper()
                   and not re.sub(r"('s|s|ed|ing|'re|'ll|n't|'ve|'d|es|ly|est|er)$", '', w.lower()) in words]
            if odd:
                warns.append(f"사전에 없는 단어 {odd}: '{txt}' (오타인지 확인)")
    if subs:
        # 자막마다 가운데 순간을 한 장씩 모아 둔다(Claude가 Read로 보고 위치·가림·번역을 확인)
        # 프레임 번호로 정확히 한 장씩(시간 창으로 고르면 창 하나에 2~3장이 걸려 뒤 장면이 밀린다)
        sel = '+'.join(f"eq(n,{round((s['a'] + s['b']) / 2 * 30)})" for s in subs[:40])
        n = min(len(subs), 40)
        run(['ffmpeg', '-y', '-v', 'error', '-i', mp4, '-vf',
             f"select='{sel}',scale=216:384,tile=8x{(n + 7) // 8}", '-frames:v', '1', '-fps_mode', 'vfr', sheet])
        oks.append(f'자막 {len(subs)}개, 장면 모음: {sheet}')

    # ── 3) 효과음 ───────────────────────────────────────
    g = gray_frames(mp4)
    motion = np.r_[0, np.abs(np.diff(g, axis=0)).mean(axis=(1, 2))]
    base = np.median(motion) + 1e-6
    cuts = c.get('cuts', []) + c.get('rank_starts', [])
    starts = [s['a'] for s in subs] + [n_['t'] for n_ in c['narr']]
    prev = None
    used = {}
    for s in sorted(c['sfx'], key=lambda x: x['t']):
        t, name = s['t'], s['name']
        lead = leading_silence(s['file'])
        if lead > 0.06:
            # 앞 무음 60ms는 오픈소스 스킬(herk-edit-kit) 숫자, 참고 채널 실측 아님 → 경고
            warns.append(f'효과음 {name} @{t:.1f}s: 파일 앞 무음 {lead:.2f}s → 소리가 늦게 들림. 앞 무음 잘라라')
        if c['genre'] in ('kp', 'dr') and t < 0.8:
            # 첫 0.8초 효과음 금지는 오픈소스 스킬 기준이라 참고 채널 근거 없음 → 경고
            warns.append(f'효과음 {name} @{t:.1f}s: 원본 소리로 시작하는 장르는 첫 0.8초 효과음 금지')
        i0, i1 = max(0, int((t - 0.35) * FPS)), int((t + 0.35) * FPS) + 1
        peak = motion[i0:i1].max() / base if i1 > i0 and i0 < len(motion) else 0
        near_cut = any(abs(t - x) <= 0.35 for x in cuts)
        near_word = any(abs(t - x) <= 0.3 for x in starts)
        why = []
        if peak >= 1.8:
            why.append(f'화면 움직임 {peak:.1f}배')
        if near_cut:
            why.append('컷')
        if near_word:
            why.append('자막/내레이션 시작')
        if not why:
            fails.append(f'효과음 {name} @{t:.1f}s: 근처에 화면 사건·컷·말 시작이 없음(뜬금없음)')
        else:
            oks.append(f"효과음 {name} @{t:.1f}s: 근거 {', '.join(why)}")
        for nr in c['narr']:
            if nr['t'] + 0.3 < t < nr['t'] + nr['d'] - 0.3:
                warns.append(f'효과음 {name} @{t:.1f}s: 내레이션 문장 한가운데를 덮음')
                break
        if prev is not None and t - prev < 1.2:
            warns.append(f'효과음 {name} @{t:.1f}s: 앞 효과음과 {t - prev:.1f}초 간격(너무 촘촘)')
        stem = re.sub(r'_\d+$', '', name)
        used[stem] = used.get(stem, 0) + 1
        prev = t
    # 반복 집계(한 종류 35%는 오픈소스 숫자라 경고만)
    # 순위 전환음은 같은 소리를 매번 쓰는 게 규칙이다(참고 순위 쇼츠 4편) → 반복 한도에서 뺀다
    trans = [x for x in c['sfx'] if x.get('event') and fits_event(re.sub(r'_\d+$', '', x['name']), x['event']) and any(k in x['event'].lower() for k in FIT[0][0])]
    for x in trans:
        st = re.sub(r'_\d+$', '', x['name'])
        used[st] = used.get(st, 0) - 1
    n_sfx = len(c['sfx']) - len(trans)
    for stem, k in used.items():
        if n_sfx >= 4 and k / n_sfx > 0.35:
            warns.append(f'효과음 {stem}이 전체의 {k / n_sfx:.0%} (한 종류 35% 넘으면 연사처럼 들림)')
    ts = sorted([x for x in c['sfx'] if x not in trans], key=lambda x: x['t'])
    for i, s in enumerate(ts):
        stem = re.sub(r'_\d+$', '', s['name'])
        same = [x for x in ts[i:] if re.sub(r'_\d+$', '', x['name']) == stem and x['t'] - s['t'] <= 30]
        if len(same) > 2:
            # "30초 안 3번 이상 반복 금지"는 근거 없음(돼지감자는 같은 소리를 컷마다 반복) → 경고
            warns.append(f'효과음 {stem}을 30초 안에 {len(same)}번 씀(국소 반복)')
            break
    if n_sfx and c['total'] / n_sfx < 2.5:
        warns.append(f"효과음 밀도 {c['total'] / n_sfx:.1f}초에 1개 (참고 채널 근거 없음, 경고만)")
    # 효과음 하나하나 크기(12/02 사용자 "지퍼 소리가 저것만 큰데 왜 못 잡았음", "평균으로 재면 안 되지, 각 효과음별 음향을 재야지")
    # make_short.py가 sfx_level.py로 파일마다 잰 값을 cues에 남긴다. 그 자리 말소리보다 크면 실패, 값이 없으면(고정 볼륨) 실패.
    for s in c['sfx']:
        if 'placed_peak' not in s:
            fails.append(f"효과음 {s['name']}@{s['t']:.2f}s: 크기를 안 잼(고정 볼륨) → make_short.py 효과음 크기 맞춤 거쳐야 함")
        elif s['placed_peak'] > s['speech']:
            fails.append(f"효과음 {s['name']}@{s['t']:.2f}s: 최대 {s['placed_peak']} > 주변 말소리 {s['speech']} (혼자 튐)")
        elif 'transition' in str(s.get('event', '')) and s['placed_peak'] < s['speech'] - 5:
            # 12/02 사용자 "순위바뀔때 아무런효과음없어 ?": 동물 편 딸깍이 말소리보다 38dB 작게 들어가 안 들림. 참고는 2~3dB 작음.
            fails.append(f"순위 전환 소리 {s['name']}@{s['t']:.2f}s: 최대 {s['placed_peak']}가 말소리 {s['speech']}보다 5dB 넘게 작음(안 들림)")
    if c['sfx'] and all('placed_peak' in s for s in c['sfx']):
        oks.append('효과음 크기: ' + ', '.join(f"{s['name']} {s['placed_peak'] - s['speech']:+.0f}dB" for s in c['sfx']))
    per10 = len(c['sfx']) / max(c['total'], 1) * 10
    oks.append(f"효과음 {len(c['sfx'])}개(10초당 {per10:.1f}개)")

    # ── 3-0) 연예인 순위 영상 짜임(12/01 사용자 "자막뿐만 아니라 영상 구성도 보라고", 돼지감자 13편 실측)
    # 13편: 컷 평균 1.6~3.1초, 영상당 컷 15~36개, 항목 3~15초, 항목마다 말하는 사람·반응 얼굴·확대·끼워 넣은 장면으로 2~5컷
    if c.get('layout') == 'rankfull' and any(s.get('style') in ('line', 'redbox', 'who') for s in subs):
        cuts = sorted(set(round(x, 2) for x in c.get('cuts', []) if x > 0.05))
        bounds = [0] + cuts + [c['total']]
        shots = [b - a for a, b in zip(bounds, bounds[1:])]
        avg = sum(shots) / len(shots)
        # 12/10 사용자 지적이 12/01 참고 실측(평균 1.6~3.1초·3.2초 넘으면 실패)을 뒤집음: 이 상한이 1~1.5초 컷을 만들어 37·44 janmang "말나오는 부분부분이 너무짧음·최소 2초",
        # 53 bp-roast "왤케 컷단위가 짧아", 16·21 iu20 "하나하나가 너무짧아"가 나왔다. 이제 평균 2초 미만이 실패(길게 가는 건 사용자 요구).
        (fails if avg < 2.0 else oks).append(f'연예인 순위 컷 평균 {avg:.1f}초(사용자 12/10 하한 2초)' + (' — 짧은 컷을 이어 붙이지 말고 말이 끝나는 긴 컷 하나로' if avg < 2.0 else ''))
        rs = c.get('rank_starts', []) + [c['total']]
        items = [b - a for a, b in zip(rs, rs[1:])]
        for k, d in enumerate(items):
            n = sum(1 for x in cuts if rs[k] < x < rs[k + 1]) + 1
            # 12/10: 항목마다 2~5컷 쪼개기 권고 삭제(사용자 "컷단위가 짧아" — 한 컷으로 길게 보여도 된다)
            if d > 16:
                warns.append(f'순위 항목 {k + 1}이 {d:.1f}초(참고 3~15초)')
        if any(x['type'] == 'black' for x in c.get('transitions', [])):
            fails.append('연예인 순위에 검은 화면 전환(돼지감자 13편 모두 하드컷)')
        line_t = sum(s['b'] - s['a'] for s in subs if s.get('style') in ('line', 'redbox'))
        cov = line_t / max(c['total'], 1)
        # 돼지감자 분석.md는 "거의 끝까지"라고만 했고 60%는 문서에 없는 숫자 → 경고
        (warns if cov < 0.6 else oks).append(f'대사 자막이 영상의 {cov:.0%}를 덮음(참고는 거의 끝까지)')
        if not c.get('has_bgm'):
            warns.append('배경음악 없음(돼지감자 13편 모두 대사 밑에 작게 깔림)')

    # ── 3-0) 배경음악 빈 구간·소리 최대치(12/02 사용자 "동물쇼츠 첨 5위때 bgm 일부러안넣은거 ?", "스킬수정해 기계적으로 하도록")
    if c.get('has_bgm') and c.get('bgm_off_spans'):
        fails.append(f"배경음악이 일부 구간만 꺼짐 {c['bgm_off_spans']} — 편 전체로 켜거나 꺼야 함")
    if 'bgm_off_spans' not in c:
        fails.append('cues에 bgm_off_spans 없음 — 최신 make_short.py로 다시 렌더')
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from level_out import true_peak, spread
    tp = true_peak(mp4)
    (fails if tp > -1 else oks).append(f'소리 최대 {tp:.1f}dBTP' + (' (-1 넘음, 찢어짐)' if tp > -1 else ''))
    lo, hi = spread(mp4)
    (fails if hi - lo > 9 else oks).append(f'장면별 소리 크기 퍼짐 {hi - lo:.1f}dB' + (' (9 넘음, level_out 필요)' if hi - lo > 9 else ''))

    # ── 3-1) 순위 전환 타이밍·목록 개수 (참고 순위 쇼츠 4편 프레임 정렬)
    if animal_black_fail(c):
        fails.append("동물 순위에 검은 화면+드럼 롤 전환(동물 순위 검은 화면은 쿵형만: transition {type:black, frames:13 또는 19, sfx:bassdrop_0})")
    for x in c.get('transitions', []):
        if x['type'] == 'cut' and x.get('sfx_t') is None:
            # 12/02 사용자 "순위 넘어갈 때 소리가 없음": 참고(동물사전·돼지감자·K팝 순위) 모두 순위 컷에 짧은 타격음이 있다
            (fails if c.get('rank_starts') else oks).append(f"하드컷 @{x['cut']:.2f}s: 전환 소리 없음" + (" — 순위 전환엔 짧은 타격음(pop) 필수" if c.get('rank_starts') else ''))
            continue
        if x['type'] == 'cut':
            lead = (x['cut'] - x['sfx_t']) * 30
            rf = trans_ref_fail(x, c.get('rank_starts'))
            if rf:
                # 12/02 사용자 "하나로 정할 게 아니라 참고할 만한 영상들의 효과음을 쓰는 게 맞지"
                fails.append(rf)
            if str(x.get('sfx', '')).startswith('dclick'):
                # 동물사전 순위 전환 딸깍 두 번은 컷 직후 0.03~0.26초에 난다(4v0·jYnf·k2w0·DdVN 소리 측정, 12/02)
                (fails if not -8 <= lead <= 1 else oks).append(f"전환 딸깍 @{x['cut']:.2f}s: 컷 기준 {-lead:+.1f}프레임")
                continue
            if not 0.5 <= lead <= 3.5:
                fails.append(f"전환 팝 @{x['cut']:.2f}s: 컷보다 {lead:.1f}프레임 앞(1~2프레임 앞이어야 함)")
            else:
                oks.append(f"전환 팝 @{x['cut']:.2f}s: 컷 {lead:.1f}프레임 앞")
        elif is_thump(x.get('sfx')):
            ff = thump_fail(x)
            fails.extend(ff)
            if not ff:
                oks.append(f"검은 화면 {(x['gap_b'] - x['gap_a']) * 30:.0f}프레임 + 쿵, 시작 {(x['sfx_t'] - x['gap_a']) * 30:+.1f}프레임")
        else:
            gl = (x['gap_b'] - x['gap_a']) * 30
            before = (x['gap_b'] - x['sfx_end']) * 30
            if not 20 <= gl <= 26:
                # 23프레임은 참고 영상 4 한 편(표본 1) 실측이라 경고
                warns.append(f"검은 화면 @{x['gap_a']:.2f}s: {gl:.1f}프레임(23프레임 안팎이어야 함)")
            if abs(x['sfx_t'] - x['gap_a']) > 1 / 30:
                # 검은 화면 전환은 참고 4편 중 영상 4 한 편(표본 1)이라 경고
                warns.append(f"드럼 롤 @{x['gap_a']:.2f}s: 검은 화면 시작과 안 맞음")
            if not 1.5 <= before <= 5:
                # 드럼 롤 3프레임 전 끊기는 참고 영상 4 한 편(표본 1) 실측이라 경고
                warns.append(f"드럼 롤 @{x['gap_a']:.2f}s: 클립 복귀 {before:.1f}프레임 전에 끝남(약 3프레임 전이어야 함)")
            else:
                oks.append(f"검은 화면 {gl:.0f}프레임 + 드럼 롤, 복귀 {before:.1f}프레임 전 끝")
    if c.get('rank_labels'):
        if c['rank_labels'] != c.get('rank_segments'):
            fails.append(f"순위 목록 {c['rank_labels']}줄인데 순위 클립은 {c.get('rank_segments')}개(개수가 같아야 함)")
        if len(c.get('transitions', [])) != max(0, c.get('rank_segments', 0) - 1):
            fails.append(f"순위 전환 {len(c.get('transitions', []))}개, 클립 사이는 {c.get('rank_segments', 0) - 1}곳 (빠진 전환 있음)")
        if not c.get('end_card'):
            warns.append('끝 순위표 없음(참고 영상 4는 0.77초 완성 목록으로 끝남)')
        else:
            oks.append(f"끝 순위표 {c['end_card'][1] - c['end_card'][0]:.2f}초")

    # ── 3-2) 그 화면에 그 소리가 어울리나 ─────────────────
    # (1) 설정에 적은 화면 사건과 소리 가족이 맞는지 표로 본다.
    # (2) 효과음마다 앞뒤 0.6초 5장을 한 줄로 뽑는다 → Claude가 Read로 보고 <완성>.sfx_review.json에
    #     [{"t": 초, "name": 이름, "seen": "화면에서 실제로 본 것", "fit": true/false}]를 쓴다. 없거나 false면 실패.
    review_p = os.path.splitext(mp4)[0] + '.sfx_review.json'
    review = json.load(open(review_p)) if os.path.exists(review_p) else []
    strip_dir = os.path.splitext(mp4)[0] + '_sfx'
    os.makedirs(strip_dir, exist_ok=True)
    for s in sorted(c['sfx'], key=lambda x: x['t']):
        t, name = s['t'], s['name']
        stem = re.sub(r'_\d+$', '', name)
        ev = s.get('event', '')
        if not ev:
            fails.append(f'효과음 {name} @{t:.1f}s: 화면 사건이 안 적힘 → 설정 sfx를 [이름, 초, "화면 사건"]으로')
        else:
            ok = fits_event(stem, ev)
            if ok is None:
                # 표에 없는 사건은 근거 미확인일 뿐 잘못이 아니다 → 경고
                warns.append(f'효과음 {name} @{t:.1f}s: 사건 "{ev}"이 어울림 표에 없음 → 표에 근거와 함께 추가하거나 소리를 바꿔라')
            elif not ok:
                # 어울림 표(FIT)는 참고 실측이 아니라 우리가 만든 표 일부. 사용자 12/01 "화면에 어울리는지" 확인은 아래 화면 확인 기록(실패)이 맡는다
                warns.append(f'효과음 {name} @{t:.1f}s: "{ev}"에 {stem} 소리는 안 어울림')
        strip = f'{strip_dir}/{t:06.2f}_{name}.jpg'
        sel = '+'.join(f'eq(n,{max(0, round((t + d) * 30))})' for d in (-0.6, -0.3, 0, 0.3, 0.6))
        run(['ffmpeg', '-y', '-v', 'error', '-i', mp4, '-vf', f"select='{sel}',scale=216:384,tile=5x1",
             '-frames:v', '1', '-fps_mode', 'vfr', strip])
        r = [x for x in review if x.get('name') == name and abs(x.get('t', -9) - t) <= 0.1]
        if not r:
            fails.append(f'효과음 {name} @{t:.1f}s: 화면을 보고 어울리는지 확인 안 함 → {strip} Read 후 {os.path.basename(review_p)}에 기록')
        elif not r[0].get('fit'):
            fails.append(f"효과음 {name} @{t:.1f}s: 화면 확인 결과 안 어울림({r[0].get('seen', '')}) → 지우거나 바꿔라")
        else:
            oks.append(f"효과음 {name} @{t:.1f}s: 화면 '{r[0].get('seen', '')}'에 어울림")

    print(f'# 검사: {os.path.basename(mp4)} ({c["total"]:.1f}초)')
    for k, lst in (('실패', fails), ('경고', warns), ('통과', oks)):
        for m in lst:
            print(f'- {k}: {m}')
    print(f'\n결과: {"실패" if fails else "통과"} (실패 {len(fails)}, 경고 {len(warns)})')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
