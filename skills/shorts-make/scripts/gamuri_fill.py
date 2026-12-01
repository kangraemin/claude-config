#!/usr/bin/env python3
"""사진판을 보고 읽은 글자를 texts.json에 채운다.
사용: gamuri_fill.py texts.json "남편|얘들아 들어와!" "남편|빨리 들어와!" ... --narr "**해설1**" "**해설2**"
 대사는 사진판 순서(s0,s1..), '이름표|글자' 형식(이름표 없으면 '|글자'). 해설은 n0,n1.. 순서."""
import sys, json
a = sys.argv[1:]
jp = a[0]
d = json.load(open(jp))
i = a.index('--narr') if '--narr' in a else len(a)
subs = a[1:i]; narr = a[i + 1:]
assert len(subs) == len(d['subs']), (len(subs), len(d['subs']))
assert len(narr) == len(d['narr']), (len(narr), len(d['narr']))
keep_s, keep_n = [], []
for e, s in zip(d['subs'], subs):
    if s == '-':   # 장면 속 같은 색 잡음(자막 아님)
        continue
    lab, txt = s.split('|', 1)
    e['label'] = lab; e['text'] = txt
    keep_s.append(e)
for e, s in zip(d['narr'], narr):
    if s == '-':
        continue
    e['text'] = s
    keep_n.append(e)
d['subs'], d['narr'] = keep_s, keep_n
json.dump(d, open(jp, 'w'), ensure_ascii=False, indent=1)
print('ok')
