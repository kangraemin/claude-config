"""문구 게이트: Figma 텍스트가 앱 소스(화면·시드 데이터)에 글자 그대로 있는지 본다.

usage: text-check.py <screens.json> <texts_dir> <src_dir> [src_dir ...]

일치율은 글자 하나('이유도' → '이유')나 따옴표 모양(‘ vs ')이 달라도 98% 를 준다. 그래서 문구는 픽셀이 아니라
문자열로 대조한다. 공백·줄바꿈은 무시하고(JSX 에서 줄이 갈리므로), 그 밖의 글자는 정확히 같아야 한다.
화면별 texts.ignore 에 동적 값(숫자·날짜·사용자 입력)을, texts.map 에 시안 오류를 고쳐 쓴 문구({시안: 앱})를 적는다.
"""
import json
import os
import re
import sys

cfg = json.load(open(sys.argv[1], encoding='utf-8'))
tdir, srcs = sys.argv[2], sys.argv[3:]


def norm(s):
    return re.sub(r'\s+', '', s)


hay = []
for d in srcs:
    for base, _, files in os.walk(d):
        if 'node_modules' in base or '__tests__' in base:
            continue
        for f in files:
            if f.endswith(('.ts', '.tsx', '.js', '.json', '.sql', '.yaml')):
                t = open(os.path.join(base, f), encoding='utf-8', errors='ignore').read()
                hay.append(norm(t.replace('\\n', '').replace("\\'", "'").replace("''", "'").replace('\\"', '"')))
hay = '\n'.join(hay)

missing = 0
checked = 0
for s in cfg['screens']:
    p = os.path.join(tdir, f"{s['name']}.json")
    if not os.path.exists(p):
        continue
    ignore = set(s.get('texts', {}).get('ignore', []))
    # 시안 오류를 고쳐 쓴 문구는 무시하지 말고 고친 문구가 있는지 본다 (무시하면 그 문구의 회귀를 못 잡는다)
    fixed = s.get('texts', {}).get('map', {})
    for t in json.load(open(p, encoding='utf-8'))['texts']:
        if t in ignore:
            continue
        t = fixed.get(t, t)
        checked += 1
        # 예문 따옴표(“…”)는 JSX 가 감싸는 경우가 많다 — 감싼 따옴표를 뗀 본문이 있으면 통과
        if norm(t) not in hay and norm(t.strip('“”"')) not in hay:
            missing += 1
            print(f'✗ {s["name"]}: "{t}"')
if missing:
    print(f'문구 {missing}/{checked}개가 소스에 없음 — 글자를 시안대로 고치거나, 동적 값·의도된 차이면 texts.ignore 에 적는다')
    sys.exit(1)
print(f'문구 OK ({checked}개)')
