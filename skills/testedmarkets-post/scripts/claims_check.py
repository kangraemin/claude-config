#!/usr/bin/env python3
"""글에 쓴 숫자가 원본 백테스트 결과 파일에 실제로 있는지 대조한다.

사용: claims_check.py <글.md> <원본파일...> [--tol 0.05] [--derived 10000,58000]
- 원본파일: report.md, *_output.md, results.csv 같은 실행 결과 (library 노트 말고 원본)
- 글의 숫자를 반올림 허용(--tol)으로 원본 숫자와 맞춘다. 연도(1800~2100 정수)는 따로 보여 준다.
- 못 찾은 숫자가 있으면 exit 1. 하나씩 출처를 찾아 고치거나, 계산으로 나온 수면 계산식을 적는다.
"""
import re, sys, argparse, pathlib

NUM = re.compile(r'(?<![\w.])[-−+]?\d+(?:[.,]\d+)?')

def nums(text):
    out = []
    for m in NUM.finditer(text):
        raw = m.group(0)
        v = raw.replace('−', '-').replace(',', '') if raw.count(',') == 1 and len(raw.split(',')[1]) == 3 else raw.replace('−', '-').replace(',', '.')
        try:
            out.append((raw, float(v), m.start()))
        except ValueError:
            pass
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('post'); ap.add_argument('sources', nargs='+')
    ap.add_argument('--tol', type=float, default=0.05)
    ap.add_argument('--derived', default='', help='원본 숫자로 직접 계산한 값(쉼표 구분). 보고에 계산식을 적는다')
    a = ap.parse_args()
    post = pathlib.Path(a.post).read_text(encoding='utf-8')
    src_vals = []
    for s in a.sources:
        src_vals += [abs(v) for _, v, _ in nums(pathlib.Path(s).read_text(encoding='utf-8', errors='ignore'))]
    src_vals += [float(x) for x in a.derived.split(',') if x.strip()]
    src_set = sorted(set(src_vals))
    trivial = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12}
    missing, years = [], set()
    for raw, v, pos in nums(post):
        av = abs(v)
        if float(av).is_integer() and 1800 <= av <= 2100:
            years.add(int(av)); continue
        if av in trivial:
            continue
        dec = len(raw.split('.')[1]) if '.' in raw else 0
        tol = max(a.tol, 0.5 * 10 ** -dec)
        if not any(abs(av - s) <= tol for s in src_set):
            line = post.count('\n', 0, pos) + 1
            ctx = post.splitlines()[line - 1].strip()[:110]
            missing.append((line, raw, ctx))
    print(f'연도 {len(years)}개(대조 안 함): {sorted(years)}')
    if not missing:
        print('PASS: 글의 숫자가 모두 원본에 있다'); return 0
    print(f'FAIL: 원본에서 못 찾은 숫자 {len(missing)}개')
    for line, raw, ctx in missing:
        print(f'  L{line}  {raw}  | {ctx}')
    return 1

if __name__ == '__main__':
    sys.exit(main())
