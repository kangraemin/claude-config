#!/usr/bin/env python3
"""쇼츠 종류에 열어 둔 베리에이션 칸 안에서, 같은 채널 직전 편과 다른 조합을 추천한다(12/05 사용자 "쇼츠 종류마다 어울리는 베리에이션을 취사선택").
칸 표는 references/variations.md 3절과 같다. 바꾸면 둘 다 고친다.
  python3 pick_variation.py <종류> <채널 접두어> [--repo 쇼츠 레포]
  종류: an-rank an-story celeb-rank kpop-fancam gukppong viral science one-scene an-moment
출력: 최근 편 조합들, RECOMMEND {"open":..,"bgm":..,"subs":..,"trans":..}
"""
import glob, itertools, json, os, sys

CELLS = {
    'an-rank':     dict(open=['hook', 'cold'], bgm=['full', 'late'], subs=['narr+think', 'narr', 'think'], trans=['cut', 'black']),
    'an-story':    dict(open=['narr1', 'cold'], bgm=['late', 'full'], subs=['narr', 'narr+green']),
    'celeb-rank':  dict(open=['cold', 'hook'], bgm=['full'], subs=['line'], trans=['cut']),
    'kpop-fancam': dict(open=['cold'], bgm=['off'], subs=['none', 'line'], frame=['full']),
    'gukppong':    dict(open=['redbox', 'cold'], bgm=['late', 'full', 'off'], subs=['line']),
    'viral':       dict(open=['cold'], bgm=['off', 'late'], subs=['line']),
    'science':     dict(open=['cold'], bgm=['off', 'full'], subs=['boxnote'], frame=['white', 'band']),
    'one-scene':   dict(open=['cold'], bgm=['off'], subs=['line'], frame=['white', 'band']),
    'an-moment':   dict(open=['narrhook', 'narr1', 'cold'], bgm=['full'], subs=['narr+think'], end=['ask', 'plain'], mark=['circle', 'spot', 'none']),
}
NOT_BUILT = {'boxnote', 'narr+green', 'circle', 'spot', 'white'}   # circle·spot은 다른 렌더러에만 있음   # 렌더러 스타일이 아직 없음


def infer(c):
    """variation 기록이 없는 옛 편은 설정 키로 짐작한다."""
    tr = (c.get('transition') or {}).get('type')
    narr = any(isinstance(g, dict) and g.get('narr') for g in c.get('segments', []))
    styles = {s[3].get('style') for g in c.get('segments', []) for s in (g.get('subs', []) if isinstance(g, dict) else []) if len(s) > 3 and isinstance(s[3], dict)}
    return dict(open='redbox' if c.get('intro') else 'narr1' if 0 < c.get('bgm_in', 0) <= 1.5 and narr else 'narrhook' if narr and isinstance((c.get('segments') or [None])[0], dict) and c['segments'][0].get('narr') and not c.get('bgm_in') and not c.get('hook') else 'hook' if c.get('hook') else 'cold',
                bgm='off' if ('bgm' in c and c['bgm'] is None) or c.get('bgm_mode') == 'off' else 'late' if c.get('bgm_mode') == 'late' or c.get('bgm_in', 0) > 1.5 else 'full',
                subs='narr+think' if 'narr' in styles and 'think' in styles else 'narr' if 'narr' in styles else 'think' if 'think' in styles else 'line',
                frame='full' if not c.get('title') else 'band', end='plain', mark='none',
                **({'trans': tr} if tr else {}), _guess=True)


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    if len(a) < 2 or a[0] not in CELLS:
        print(__doc__); sys.exit(2)
    kind, prefix = a
    if not prefix.strip():
        print('FAIL 채널 접두어가 비었다(예: an, nm, kp-en)'); sys.exit(2)
    repo = sys.argv[sys.argv.index('--repo') + 1] if '--repo' in sys.argv else os.path.expanduser('~/programming/vibecoding/쇼츠')
    eps = sorted(glob.glob(f'{repo}/episodes/{prefix}*.json'), key=os.path.getmtime)
    used = []
    for p in eps[-5:]:
        cfg = json.load(open(p))
        v = cfg.get('variation') or infer(cfg)
        used.append(v)
        print(f'{os.path.basename(p)}: {json.dumps(v, ensure_ascii=False) if v else "(기록 없음)"}')
    cell = CELLS[kind]
    keys = list(cell)
    combos = [dict(zip(keys, c)) for c in itertools.product(*cell.values())]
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
    print('NOTE 접두어가 다른 종류 편을 섞어 잡으면(예: kp에 직캠과 순위) 접두어를 더 길게 준다(예: kp-en-fancam).')
    print('RECOMMEND ' + json.dumps(best, ensure_ascii=False))
    if any(best[k] in NOT_BUILT for k in keys):
        print('NOTE 이 조합엔 아직 렌더러 스타일이 없는 선택이 있다. 먼저 만든다.')


if __name__ == '__main__':
    main()
