#!/bin/bash
# 매일 쇼츠 학습: 인기 쇼츠 10편 수집(모델 없음) → Claude 1회가 보고 배우고 스킬 고치고 1편 만들어 보냄.
# launchd com.ram.shorts-daily-learn 이 매일 09:30에 부른다. 로그: ~/.cache/shorts-daily-learn.log
# CLAUDE_P_MAX=1  (이 스크립트가 부르는 claude -p 총 횟수. 하루 1회)
set -u
CLAUDE_P_MAX=1
DATE=$(date +%F)
REPO=/Users/ram/programming/vibecoding/쇼츠
SK=/Users/ram/.claude/skills/shorts-make
LOCK=/tmp/shorts-daily-learn.lock
[ -e "$LOCK" ] && { echo "[$DATE] 이미 도는 중"; exit 0; }
touch "$LOCK"; trap 'rm -f "$LOCK"' EXIT
[ -f "$REPO/trend/$DATE/learned.md" ] && { echo "[$DATE] 오늘 학습 끝남"; exit 0; }

/opt/homebrew/bin/python3 "$SK/scripts/daily_trend.py" --date "$DATE" || exit 1

CALLS=0
if [ "$CALLS" -lt "$CLAUDE_P_MAX" ]; then
  CALLS=$((CALLS+1))
  cd "$REPO" && bash /Users/ram/.claude/scripts/claude-p.sh -p \
    "shorts-make 스킬을 열고 references/daily-learn.md 의 '매일 학습' 절차를 trend/$DATE 로 끝까지 실행해라. 묻지 말고 끝내라." \
    --model opus --permission-mode bypassPermissions
fi
