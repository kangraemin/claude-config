#!/bin/bash
# 매주 월·수·금 10:00(한국 시각)에 auto_run.sh 실행. tmux -L gh 의 testedmarkets-blog 세션에서 caffeinate -is로 구동.
# 시작: tmux -L gh new-session -d -s testedmarkets-blog "caffeinate -is bash ~/.claude/skills/testedmarkets-post/scripts/auto_loop.sh"
D=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$HOME/.cache/testedmarkets-auto/logs"
while true; do
  now=$(date +%s); best=""
  for d in 0 1 2 3 4 5 6 7; do
    day=$(date -v+${d}d +%Y-%m-%d); dow=$(date -v+${d}d +%u)
    if [ "$dow" = 1 ] || [ "$dow" = 3 ] || [ "$dow" = 5 ]; then
      t=$(date -j -f "%Y-%m-%d %H:%M" "$day 10:00" +%s)
      if [ "$t" -gt "$now" ]; then best=$t; bday=$day; break; fi
    fi
  done
  echo "$(date) next $bday 10:00"
  sleep $((best-now))
  bash "$D/auto_run.sh" "$bday" >> "$HOME/.cache/testedmarkets-auto/logs/sched.out" 2>&1
  sleep 5
done
