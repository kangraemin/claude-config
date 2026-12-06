#!/usr/bin/env python3
"""쇼츠 렌더 전에 긴 유튜브 원본의 구간별 재밌는 순간 기록을 강제한다(12/07 사용자 "원본볼때마다 구간별로 재밌는포인트 텍스트로저장해둔다며 … 훅으로 다 만들어").
PreToolUse Bash: python3 ... episodes/<편>.json 을 렌더하려 하면 moments.check_fail 을 돌려 실패면 막는다.
yt-dlp로 유튜브 원본을 받으면(PostToolUse) 순간 기록 방법을 알려 준다."""
import json, os, re, sys
d = json.load(sys.stdin)
cmd = (d.get('tool_input') or {}).get('command', '') or ''
if '쇼츠' not in (d.get('cwd') or '') + cmd: sys.exit(0)
sys.path.insert(0, os.path.expanduser('~/.claude/skills/shorts-make/scripts'))
if d.get('hook_event_name') == 'PostToolUse':
    if re.search(r'(^|[;&|(]\s*)yt-dlp\s', cmd) and re.search(r'youtube\.com/watch|youtu\.be/', cmd):
        print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PostToolUse', 'additionalContext':
            '유튜브 원본을 받았다. 쇼츠 하나만 만들고 버리지 말고 원본을 끝까지 훑어 구간별 재밌는 순간을 남긴다: '
            'moments.py add --url U --a 초 --b 초 --what "장면" --why "왜 재밌나", 다 보면 moments.py scanned --url U --to 길이 --dur 길이. '
            '쇼츠 한 편이 되는 순간은 새 편으로 만든다. 기록이 없으면 렌더와 보내기가 막힌다.'}}, ensure_ascii=False))
    sys.exit(0)
if not re.search(r'python3?\s+\S*(make_short|build_|copy_|ce1_make|vb1_build)\S*\.py', cmd): sys.exit(0)
import moments
cwd = d.get('cwd') or os.getcwd()
bad = []
for ep in re.findall(r'(\S*episodes/[\w.\-]+\.json)', cmd):
    p = ep if os.path.isabs(ep) else os.path.join(cwd, ep)
    try: r = moments.check_fail(json.load(open(p)))
    except Exception: continue
    if r: bad.append(f'{os.path.basename(p)}: {r}')
if bad:
    print('렌더 막음 — 긴 원본의 구간별 재밌는 순간 기록이 먼저다(사용자 12/07).\n' + '\n'.join(bad) +
          '\n원본 전체를 보고 moments.py add·scanned로 남긴 뒤 다시 렌더한다. 찾은 순간 중 한 편이 되는 건 새 쇼츠로 만든다.', file=sys.stderr)
    sys.exit(2)
