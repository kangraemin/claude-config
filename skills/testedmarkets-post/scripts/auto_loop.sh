#!/bin/bash
# 매주 월·수·금 10:00(한국 시각)에 auto_run.sh 실행. tmux -L gh 의 testedmarkets-blog 세션에서 caffeinate -is로 구동.
# 시작: tmux -L gh new-session -d -s testedmarkets-blog "caffeinate -is bash ~/.claude/skills/testedmarkets-post/scripts/auto_loop.sh"
# CLAUDE_P_MAX=1  (회차당 1번. 다시 돌리기는 result.json이 있을 때만 해서 모델을 다시 부르지 않는다. auto_run.sh도 1로 막는다)
# 12/07: 재부팅(03:22) 뒤 10:15에 루프를 다시 켜면 그날 회차를 건너뛰었다 → 켜질 때 오늘 회차가 지났는데 안 돌았으면 바로 돌린다.
# 12/07: 11/13·12/02·12/04 세 회차 모두 글(result.json READY)은 만들고 발행 전에 끊겨 published.log가 0건이었다
#        → 돌린 뒤 그날 로그에 RESULT 줄이 없고 result.json이 있으면 한 번 더 돌려 발행만 한다.
D=$(cd "$(dirname "$0")" && pwd)
B=$HOME/.cache/testedmarkets-auto
L=$B/logs
mkdir -p "$L"

run_day() {
  bash "$D/auto_run.sh" "$1" >> "$L/sched.out" 2>&1
  if ! grep -q "^RESULT:" "$L/$1.log" 2>/dev/null && [ -f "$B/$1/result.json" ]; then
    echo "$(date) $1 RESULT 없음 → 발행만 다시 실행" >> "$L/sched.out"
    bash "$D/auto_run.sh" "$1" >> "$L/sched.out" 2>&1
  fi
}

# 켜질 때: 오늘이 월·수·금이고 10:00이 지났는데 오늘 회차가 끝나지 않았으면 바로 돌린다.
today=$(date +%Y-%m-%d); dow=$(date +%u)
if { [ "$dow" = 1 ] || [ "$dow" = 3 ] || [ "$dow" = 5 ]; } && [ "$(date +%H%M)" -ge 1000 ] \
   && ! grep -q "^RESULT: \(OK\|SKIP\)" "$L/$today.log" 2>/dev/null; then
  echo "$(date) 켜질 때 오늘 회차 $today 놓침 → 바로 실행"
  [ "${DRY:-0}" = 1 ] || run_day "$today"
fi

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
  [ "${DRY:-0}" = 1 ] && exit 0
  sleep $((best-now))
  run_day "$bday"
  sleep 5
done
