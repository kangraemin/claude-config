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
# 틱톡 채널별 인기 후보(모델 없음). 실패해도 유튜브 학습은 계속 돈다.
/opt/homebrew/bin/python3 "$SK/scripts/tiktok_daily.py" --date "$DATE" || echo "[$DATE] tiktok_daily 실패, 계속"
# 12/13: 10편 중 9편이 유튜브 로그인 요구로 실패했고 시간을 두고 다시 받으니 됐다 → 틱톡 수집 뒤 빠진 편만 다시 받는다
if grep -q '"error"' "$REPO/trend/$DATE/index.json"; then
  # 막힘은 약 20분 뒤 풀렸다(12/13 실측: 10분 뒤 아직 막힘, 20분 뒤 풀림). 바로 다시 부르면 요청만 더 쌓인다
  for w in 1500 1500; do
    sleep "$w"
    /opt/homebrew/bin/python3 "$SK/scripts/daily_trend.py" --date "$DATE" --refetch || echo "[$DATE] 다시 받기 실패, 계속"
    grep -q '"error"' "$REPO/trend/$DATE/index.json" || break
  done
fi
# 사용자가 폰에서 고르게 올리고(push), 어제까지 고른 결과를 받는다(pull). 실패해도 계속.
/opt/homebrew/bin/python3 "$REPO/scripts/tiktok_picker_push.py" "$DATE" || echo "[$DATE] tiktok_picker_push 실패, 계속"
/opt/homebrew/bin/python3 "$REPO/scripts/tiktok_picker_pull.py" || echo "[$DATE] tiktok_picker_pull 실패, 계속"
# 완성 칩: 유튜브에 올라간 편은 링크로 바꾸고 R2 mp4를 지운다
/opt/homebrew/bin/python3 "$REPO/scripts/done_sync.py" || echo "[$DATE] done_sync 실패, 계속"

CALLS=0
if [ "$CALLS" -lt "$CLAUDE_P_MAX" ]; then
  CALLS=$((CALLS+1))
  cd "$REPO" && bash /Users/ram/.claude/scripts/claude-p.sh -p \
    "shorts-make 스킬을 열고 references/daily-learn.md 의 '매일 학습' 절차를 trend/$DATE 로 끝까지 실행해라. 묻지 말고 끝내라." \
    --model opus --permission-mode bypassPermissions
fi
