#!/bin/bash
# 세션을 종료하고 tmux 안에서 --resume 으로 다시 띄운다 (새 autoCompactWindow 적용 → 첫 요청에서 자동 압축).
# usage: restart-compact.sh <pid> <session-id> <cwd> <name>
set -u
pid=$1 id=$2 cwd=$3 name=$4
msg="컨텍스트가 커져서 세션을 재시작했어(자동 압축 적용). 재시작 직전까지 하던 작업을 이어서 계속 진행해줘."
kill -TERM "$pid" 2>/dev/null
for i in $(seq 1 30); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
kill -0 "$pid" 2>/dev/null && { echo "종료 안 됨: $pid"; exit 1; }
tmux has-session -t "$name" 2>/dev/null && name="$name-$(date +%H%M)"
tmux new-session -d -s "$name" -c "$cwd" claude --dangerously-skip-permissions --remote-control "$name" --resume "$id" "$msg"
echo "재시작: $name (tmux) ← $id"
