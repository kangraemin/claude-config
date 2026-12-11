"""보내기 전 배경음악 크기 검사. 렌더러가 남긴 <완성>.mix.json을 본다. 기록이 없으면 실패.
기록: {"duration":초, "speech_lufs":x, "bgm_lufs":y(섞인 크기)} 또는 {"duration":초, "bgm_off":"이유", "source_music_ratio":0.72}
기준: 음악이 말소리보다 3~7dB 작아야 한다(사용자 2026-11-07 약 5dB, 12/03 "비지엠왤케작음 ?"). ±2dB는 우리가 정한 여유.
음악을 끄려면 원본 자체 배경 비율(음악 또는 -35dBFS 넘는 배경 소리, source_music.py) 0.5 이상이어야 한다. 0.5 이상인데 깔면 실패(12/05). 쓰기: mix_check.py 영상 [--mix 기록]"""
import json, math, os, re, subprocess, sys
BELOW = 5.0
SILENT = -60.0      # 이보다 작으면 원본 소리 없음
MUSIC_ONLY = -14.0  # 음악만 깔 때 크기(유튜브 재생 기준 -14 LUFS)


def lufs(f, d):
    r = subprocess.run(['ffmpeg', '-nostats', '-t', str(d), '-i', f, '-vn', '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr
    return float(re.findall(r'I:\s*(-?[\d.]+) LUFS', r)[-1])


def fit(speech, bgm, total, below=BELOW):
    """음악에 줄 gain(dB)과 기록. 말소리(섞기 전)와 음악을 각각 재서 below만큼만 작게 한다."""
    s, b = lufs(speech, total), lufs(bgm, total)
    if s <= SILENT:   # 12/06 하지원 TOP5: 원본 노래(음원 소유권 주장 위험)를 통째로 빼서 말소리가 없다 → 음악만 MUSIC_ONLY 크기로
        g = MUSIC_ONLY - b
        print(f'말소리 없음({s:.1f}) 음악 {b:.1f} LUFS → 음악만 {MUSIC_ONLY} LUFS로 {g:+.1f}dB')
        return g, dict(speech_lufs=s, bgm_lufs=round(b + g, 2), music_only=True)
    g = s - below - b
    print(f'말소리 {s:.1f} 음악 {b:.1f} LUFS → 음악 {g:+.1f}dB')
    return g, dict(speech_lufs=s, bgm_lufs=round(b + g, 2))


def own_music(wav, total):
    """섞기 전 원본 소리의 음악 비율(0~1)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from source_music import music_ratio
    return music_ratio(wav, 0, total)


VOCAL_TOL = 0.3   # 보컬·드롭이 펀치에서 이만큼 안에 들어와야 한다(12/11 드림필름 3편 실측 차 0.03~0.4초, docs/ref-dreamfilm/분석.md)


def punch_of(e):
    """완성본 펀치 초: vocal_at(직접 적음) > arc['전'] 시작. 없으면 None."""
    if e.get('vocal_at') is not None: return float(e['vocal_at'])
    a = e.get('arc')
    try: return float(a['전'][0]) if isinstance(a, dict) and a.get('전') else None
    except Exception: return None


def vocal_plan(e, info, total):
    """12/11 사용자 "웃긴게 시작될때 보컬이시작되잖아": 곡 보컬(연주곡은 드롭) 입장 vocal_in[i]이 펀치에 오게 곡 시작을 거꾸로 잡는다.
    info = bgm.json 곡 기록(vocal_in, dur). 고르는 곡 지점: vocal_pick(번호)이 있으면 그것, 없으면 펀치보다 늦고 끝까지 곡이 남는 첫 입장.
    → dict(at=펀치, entry=곡 초, start=bgm_start) 또는 None"""
    at = punch_of(e); vi = (info or {}).get('vocal_in') or []
    if at is None or not vi: return None
    if e.get('vocal_pick') is not None:
        v = vi[int(e['vocal_pick'])]
    else:
        ok = [v for v in vi if v >= at and (not info.get('dur') or info['dur'] - (v - at) >= total)]
        v = (ok or [v for v in vi if v >= at] or [vi[-1]])[0]
    return dict(at=round(at, 2), entry=v, start=round(max(0.0, v - at), 2))


RULE = 'music+bed-35'  # source_music.py 판정 기준. 옛 기준(음악만) 기록은 실패로 본다(12/05 via1).


def write(out, total, ratio, rec=None):
    r = dict(duration=round(total, 3), source_music_ratio=round(ratio, 3), ratio_rule=RULE, **(rec or dict(bgm_off='원본 음악')))
    json.dump(r, open(out + '.mix.json', 'w'), ensure_ascii=False)

def check(v, mp):
    if not os.path.exists(mp): return f'음악 크기 기록 없음: {mp}'
    m = json.load(open(mp))
    d = float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',v],capture_output=True,text=True).stdout)
    if abs(d - m.get('duration', -9)) > 0.3: return '기록과 영상 길이가 다름(다른 영상의 기록)'
    if m.get('ratio_rule') != RULE:
        return '원본 배경 판정을 옛 기준(음악만)으로 잼 — 큰 배경 소리도 세는 지금 렌더러로 다시 렌더(12/05 "자체배경이랑 겹치는데")'
    if m.get('bgm_off'):
        try:   # 사용자가 그 편에서 배경음악을 빼라고 한 편(req_checks.BGM_NONE, 사용자 원문이 붙은 고정 목록)은 원본 음악 비율과 상관없이 끈다(12/10 46 "bgm빼버려")
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from req_checks import BGM_NONE
            nm = os.path.basename(v).rsplit('.', 1)[0]
            if any(p.search(nm) for p, _ in BGM_NONE): return None
        except ImportError: pass
        r = m.get('source_music_ratio', 0)
        th = m.get('off_ratio', 0.5)   # 렌더러가 적은 끄는 기준(국뽕 0.25, 12/05 "브금 넣으니까 번잡")
        return None if r >= th else f'배경음악을 껐는데 원본 음악이 {r:.0%}뿐(기준 {th:.0%})'
    if m.get('source_music_ratio') is None: return '원본 음악 비율을 안 잼'
    if m['source_music_ratio'] >= m.get('off_ratio', 0.5): return f"원본 자체 배경(음악·큰 배경 소리)이 {m['source_music_ratio']:.0%}인데 우리 배경음악을 또 깔았음"
    if 'speech_lufs' not in m or 'bgm_lufs' not in m: return '말소리·음악 크기가 안 적힘'
    if m.get('music_only'):
        if m['speech_lufs'] > SILENT: return '음악만이라고 적었는데 원본 소리가 있음'
        return None if abs(m['bgm_lufs'] - MUSIC_ONLY) <= 2 else f"음악만인데 크기 {m['bgm_lufs']} LUFS(목표 {MUSIC_ONLY}±2)"
    g = m['speech_lufs'] - m['bgm_lufs']
    if not 3 <= g <= 7: return f'음악이 말소리보다 {g:.1f}dB 작음(3~7이어야 함)'

if __name__ == '__main__':
    v = sys.argv[1]
    mp = sys.argv[sys.argv.index('--mix')+1] if '--mix' in sys.argv else v + '.mix.json'
    e = check(v, mp)
    print('MIX FAIL ' + e if e else 'MIX PASS'); sys.exit(1 if e else 0)
