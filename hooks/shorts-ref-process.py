#!/usr/bin/env python3
"""UserPromptSubmit: 쇼츠 세션에서 사용자가 영상 링크(참고)를 주면 5단계 순서를 다시 붙인다(12/07 사용자 "참고영상을주거나하면 1~5 … 스킬화 또는 훅화").
지키는지는 gate.py(moments_fail·arc_fail·ref_cover_fail)와 shorts-moments-guard.py가 기계로 막는다."""
import json, re, sys
d = json.load(sys.stdin)
if '쇼츠' not in (d.get('cwd') or ''): sys.exit(0)
if not re.search(r'(youtube\.com/(shorts|watch)|youtu\.be/|tiktok\.com/|douyin\.com/|instagram\.com/reel)', d.get('prompt', '')): sys.exit(0)
print(json.dumps({'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit', 'additionalContext':
    '참고 영상이 왔다. shorts-make SKILL.md "참고 영상을 받으면 5단계"를 따른다: '
    '1 참고도 원본을 가공한 것이니 찐 원본(긴 영상)을 찾아 전체로 받는다(ref_locate로 확인). '
    '2 원본을 끝까지 보고 구간별 재밌는 부분을 moments.py add로 남긴다(scanned까지). '
    '3 참고가 쓴 원본 구간이 왜 재밌었는지 moments.py add --ref <참고 링크>로 남긴다. '
    '4 2·3을 바탕으로 재미의 기승전결(arc 기·승·전·결)이 있는 쇼츠를 만든다(참고 이야기는 결말까지 + 원본에서 더). '
    '5 기록은 clips/moments.csv에 남아 다음에 moments.py find로 찾고 moments.py get으로 그 구간만 다시 받는다.'}}, ensure_ascii=False))
