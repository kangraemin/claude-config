#!/bin/bash
# contest-tg 를 백그라운드 에이전트가 다 끝난 뒤 한 번 재시작한다(TELEGRAM_STATE_DIR 적용용, 2026-10-22). 최대 12시간 기다린다.
T=/opt/homebrew/bin/tmux
for i in $(seq 1 144); do
  pane=$($T capture-pane -pt contest-tg 2>/dev/null) || exit 0
  if ! echo "$pane" | grep -qE '[0-9]+ agents?|esc to interrupt'; then
    $T kill-session -t contest-tg
    sleep 3
    launchctl kickstart -k gui/$(id -u)/com.ram.contest-tg
    echo "$(date '+%F %T') restarted" >> ~/.claude/session-board/contest-tg-restart.log
    exit 0
  fi
  sleep 300
done
