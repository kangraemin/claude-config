#!/bin/bash
# usage: autocompact-when-idle.sh <project-substr> <ghostty-tab-substr>
# 세션이 쉬는 상태(마지막 assistant end_turn + 20초 무변화)일 때만 /autocompact 250k 입력, 적용 확인까지 반복.
p="$1"; tab="$2"
for i in $(seq 1 240); do
  f=$(find ~/.claude/projects -maxdepth 2 -path "*$p*" ! -path '*tmp*' -name '*.jsonl' -print0 | xargs -0 ls -t | head -1)
  grep -q 'set to 250k' "$f" && { echo "$p: applied"; exit 0; }
  age=$(( $(date +%s) - $(stat -f %m "$f") ))
  idle=$(python3 - "$f" <<'PY'
import json,sys
last=None
for l in open(sys.argv[1]):
    try:d=json.loads(l)
    except:continue
    if d.get('type') in('assistant','user'):last=d
m=(last or {}).get('message',{})
print('y' if last and last['type']=='assistant' and m.get('stop_reason')=='end_turn' else 'n')
PY
)
  if [ "$idle" = y ] && [ "$age" -ge 20 ]; then
    ~/.claude/scripts/ghostty-type.sh "$tab" "/autocompact 250k"; sleep 40
  else sleep 30; fi
done
echo "$p: gave up"
