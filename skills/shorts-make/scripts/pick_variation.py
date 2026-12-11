#!/usr/bin/env python3
"""쇼츠 종류에 열어 둔 베리에이션 칸 안에서, 같은 채널 직전 편과 다른 조합을 추천한다(12/05 사용자 "쇼츠 종류마다 어울리는 베리에이션을 취사선택").
칸 표는 references/variations.md 3절과 같다. 바꾸면 둘 다 고친다.
  python3 pick_variation.py <종류> <편 파일 패턴> [--not 빼는글자] [--repo 쇼츠 레포]
  패턴은 episodes/ 안 파일 이름 glob이다(* 없으면 접두어로 본다). 예:
    동물 순위 'an-en-*top5', 동물 한 장면 'an-en-*' --not top5, K팝 직캠 'kp-en-*fancam*', 연예인 순위 'kp-en-' --not fancam
  종류: an-rank an-story celeb-rank kpop-fancam gukppong viral science one-scene an-moment social punch
출력: 최근 편 조합들, RECOMMEND {"open":..,"bgm":..,"subs":..,"trans":..}
"""
import glob, itertools, json, os, sys

CELLS = {
    'an-rank':     dict(open=['hook', 'cold'], bgm=['full', 'late'], subs=['narr+think', 'narr', 'think'], trans=['cut', 'black']),
    'an-story':    dict(open=['narr1', 'cold'], bgm=['late', 'full'], subs=['narr', 'narr+green']),
    'celeb-rank':  dict(open=['cold', 'hook'], bgm=['full'], subs=['line'], trans=['cut']),
    'kpop-fancam': dict(open=['cold'], bgm=['off'], subs=['none', 'line'], frame=['full']),
    'gukppong':    dict(open=['redbox', 'narrsetup', 'narrhook', 'cold'], bgm=['late', 'full', 'off'], subs=['line', 'narrchunk'], end=['remark', 'ask', 'plain']),
    'viral':       dict(open=['cold', 'narrsetup'], bgm=['off', 'late'], subs=['line'], end=['remark', 'ask', 'plain']),
    'science':     dict(open=['cold'], bgm=['off', 'full'], subs=['boxnote'], frame=['white', 'band']),
    'one-scene':   dict(open=['cold'], bgm=['off'], subs=['line'], frame=['white', 'band']),
    'an-moment':   dict(open=['narrhook', 'narr1', 'cold'], bgm=['full'], subs=['narr+think', 'dub'], end=['ask', 'plain'], mark=['circle', 'spot', 'none']),   # dub: 12/09 R15 DZhUK7c21xM, 렌더러 build_dub.py
    'social':      dict(open=['narrhook'], bgm=['off'], subs=['narrbox'], end=['remark']),   # 해외 사회현상 소개(R10 평양냉면 9KoKnh45NRA)
    'punch':       dict(open=['cold'], bgm=['full', 'off'], subs=['line', 'narr+think'], brk=['card', 'still', 'flash', 'spot']),   # 12/09 포맷 O 끊고 한 방(docs/ref-juys/분석.md), make_short.py card·still·freeze·flash
}
NOT_BUILT = set()   # 12/05 boxnote·narr+green·circle·spot·white·강조색 전부 make_short.py에 만들고 시험 렌더로 확인함. 새 값을 칸에 넣었는데 렌더러가 없으면 여기에 적는다


def infer(c):
    """variation 기록이 없는 옛 편은 설정 키로 짐작한다."""
    tr = (c.get('transition') or {}).get('type')
    narr = any(isinstance(g, dict) and g.get('narr') for g in c.get('segments', []))
    styles = ({'narr'} if narr else set()) | {s[3].get('style') for g in c.get('segments', []) for s in (g.get('subs', []) if isinstance(g, dict) else []) if len(s) > 3 and isinstance(s[3], dict)}
    segs = [g for g in c.get('segments', []) if isinstance(g, dict)]
    first_narr = bool(segs) and bool(segs[0].get('narr'))
    # narrsetup: 처음 2구간 넘게 짧은 미리보기 장면마다 내레이션(R9 별개다이쓔 0~5.5초)
    setup = len(segs) >= 2 and all(g.get('narr') and 'src' in g and g['src'][1] - g['src'][0] <= 2.5 for g in segs[:2])
    vc = c.get('voice_color') or [255, 255, 255]
    last = segs[-1] if segs else {}
    endtxt = ' '.join(map(str, last.get('narr', []))).rstrip()
    return dict(open='redbox' if c.get('intro') else 'narr1' if 0 < c.get('bgm_in', 0) <= 1.5 and narr else 'narrsetup' if setup else 'narrhook' if first_narr and not c.get('bgm_in') and not c.get('hook') else 'hook' if c.get('hook') else 'cold',
                bgm='off' if ('bgm' in c and c['bgm'] is None) or c.get('bgm_mode') == 'off' else 'late' if c.get('bgm_mode') == 'late' or c.get('bgm_in', 0) > 1.5 else 'full',
                subs='narrchunk' if c.get('narr_chunk') else 'narrbox' if c.get('narr_style') == 'box' else 'boxnote' if 'boxnote' in styles else 'narr+green' if narr and vc[1] > 180 and vc[0] < 100 else 'narr+think' if 'narr' in styles and 'think' in styles else 'narr' if 'narr' in styles else 'think' if 'think' in styles else 'line',
                frame='white' if c.get('page') == 'white' else 'full' if not c.get('title') or c.get('layout') == 'fancam' else 'band',
                end='ask' if endtxt.endswith('?') else 'remark' if endtxt else 'plain',
                mark=next((m[2] for g in segs for m in g.get('marks', []) if m[2] in ('circle', 'spot')), 'none'),
                **({'trans': tr} if tr else {}),
                **({'brk': 'card' if any(g.get('card') for g in segs) else 'still' if any(g.get('still') for g in segs) else 'spot' if any(g.get('freeze') and any(m[2] == 'spot' for m in g.get('marks', [])) for g in segs) else 'flash'} if any(g.get(k) for g in segs for k in ('card', 'still', 'freeze', 'flash')) else {}), _guess=True)


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    if len(a) < 2 or a[0] not in CELLS:
        print(__doc__); sys.exit(2)
    kind, prefix = a[0], a[1]
    if not prefix.strip('* '):
        print('FAIL 편 파일 패턴이 비었다(예: an-en-*top5, nm, kp-en-*fancam*)'); sys.exit(2)
    repo = sys.argv[sys.argv.index('--repo') + 1] if '--repo' in sys.argv else os.path.expanduser('~/programming/vibecoding/쇼츠')
    pat = prefix if '*' in prefix else prefix + '*'
    nots = [sys.argv[i + 1] for i, x in enumerate(sys.argv) if x == '--not']
    eps = sorted((p for p in glob.glob(f'{repo}/episodes/{pat}.json') if not any(n in os.path.basename(p) for n in nots)), key=os.path.getmtime)
    if not eps:
        print(f'NOTE {pat} 에 맞는 편이 없다(이 종류 첫 편). 칸 안 첫 조합을 추천한다.')
    used = []
    for p in eps[-5:]:
        cfg = json.load(open(p))
        v = cfg.get('variation') or infer(cfg)
        used.append(v)
        print(f'{os.path.basename(p)}: {json.dumps(v, ensure_ascii=False) if v else "(기록 없음)"}')
    cell = CELLS[kind]
    keys = list(cell)
    combos = [dict(zip(keys, c)) for c in itertools.product(*cell.values())]
    # redbox는 copy_gukppong_nm1.py 전용이라 내레이션이 없다 → 내레이션 끝(remark·ask)과 같이 못 쓴다
    combos = [c for c in combos if not (c.get('open') == 'redbox' and c.get('end') in ('remark', 'ask'))]
    last = next((v for v in reversed(used) if v), None)
    recent = [v for v in used if v]
    # 직전 편과 다른 것 중, 최근 5편에 덜 쓰인 것 → 아직 못 만든 스타일은 뒤로
    def score(c):
        same_axes = sum(1 for k in keys if last and last.get(k) == c[k])
        seen = sum(1 for v in recent if all(v.get(k) == c[k] for k in keys))
        return (c == {k: (last or {}).get(k) for k in keys}, any(c[k] in NOT_BUILT for k in keys), seen, same_axes)
    best = sorted(combos, key=score)[0]
    if last and last.get('_guess'):
        print('NOTE 직전 편은 variation 기록이 없어 설정 키로 짐작했다. 짐작이 맞는지 직전 편을 보고 확인한다.')
    print('NOTE 위 목록에 다른 종류 편이 섞였으면 패턴을 좁히거나 --not 으로 뺀다(예: an-en-* --not top5).')
    print('RECOMMEND ' + json.dumps(best, ensure_ascii=False))
    if any(best[k] in NOT_BUILT for k in keys):
        print('NOTE 이 조합엔 아직 렌더러 스타일이 없는 선택이 있다. 먼저 만든다.')


if __name__ == '__main__':
    main()
