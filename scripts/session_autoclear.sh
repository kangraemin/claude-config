#!/bin/bash
# CLAUDE_P_MAX=0 — 이 스크립트는 헤드리스 호출을 하지 않는다(tmux 입력만).
# 오래 도는 Claude tmux 세션 대화를 주기적으로 비워 토큰을 아낀다(11/15 "clear를 주기적으로 계속해줄순없나", "sns세션에도적용시켜").
# 사용: session_autoclear.sh <tmux 세션> [--dry]   (launchd com.ram.session-autoclear 가 10분마다 대상마다 부름)
# 단계: ① 한가함 확인 → 세션에 "CronList 전부 파일로 저장" 지시 ② 다음 회차에 저장 파일이 있고 여전히 한가하면 /clear → "파일대로 cron 다시 걸기" 지시.
# 한가함 = ~/.claude/sessions/<pid>.json status=idle 이 10분 넘게 + 서브에이전트 기록 10분 넘게 안 바뀜 + 입력창 빔. 지난 clear 뒤 2시간 지나야 함.
S=$1; DRY=$2; D=~/.claude/session-autoclear/$S; mkdir -p $D; LOG=$D/log
log(){ echo "$(date '+%m-%d %H:%M') $*" >> $LOG; [ -n "$DRY" ] && echo "$*"; }
tmux has-session -t "$S" 2>/dev/null || exit 0
pid=$(tmux display -p -t "$S" '#{pane_pid}'); sf=~/.claude/sessions/$pid.json
[ -f "$sf" ] || { log "skip: sessions/$pid.json 없음"; exit 0; }
read st upd sid < <(python3 -c "import json;d=json.load(open('$sf'));print(d.get('status'),d.get('statusUpdatedAt',0)//1000,d.get('sessionId'))")
now=$(date +%s)
[ "$st" = idle ] || { log "skip: $st"; exit 0; }
[ $((now-upd)) -ge 600 ] || { log "skip: 한가한 지 $(( (now-upd)/60 ))분"; exit 0; }
sub=$(find ~/.claude/projects/*/"$sid" -type f -mmin -10 2>/dev/null | head -1)
[ -z "$sub" ] || { log "skip: 서브에이전트 기록 갱신 중"; exit 0; }
tmux capture-pane -p -t "$S" | python3 -c "import sys;l=[x for x in sys.stdin if '❯' in x];sys.exit(0 if l and l[-1].replace('\xa0',' ').strip()=='❯' else 1)" || { log "skip: 입력창에 글자"; exit 0; }  # 입력창은 ❯+NBSP
[ -f $D/.cleared ] && [ $(( (now-$(stat -f %m $D/.cleared))/60 )) -lt 120 ] && { log "skip: 지난 clear 2시간 안"; exit 0; }
if [ "$S" = contest-new ]; then J=/Users/ram/programming/vibecoding/공모전/_radar/jobs
  [ -n "$(find $J -maxdepth 1 -name '*.done' -newer $J/.last_board_check 2>/dev/null)" ] && { log "skip: 처리 안 된 .done"; exit 0; }; fi
F=$D/crons.json
[ -n "$DRY" ] && { echo "WOULD $( [ -f $F ] && echo CLEAR || echo SAVE-CRONS )"; exit 0; }
send(){ tmux send-keys -t "$S" -l "$1"; sleep 1; tmux send-keys -t "$S" Enter; sleep 4
  tmux capture-pane -p -t "$S" | tail -5 | grep -qF "${1:0:20}" && tmux send-keys -t "$S" C-m; }
if [ ! -f $F ] || [ $(( (now-$(stat -f %m $F))/60 )) -gt 30 ]; then
  rm -f $F
  send "[자동 clear 준비 — session_autoclear.sh] CronList를 불러 걸린 cron 전부를 $F 에 JSON 배열 [{\"cron\",\"recurring\",\"prompt\"(전문 그대로)}]로 저장해. 다른 일은 하지 말고 'CRON SAVED N' 한 줄로 끝."
  log "cron 저장 지시"; exit 0
fi
python3 -c "import json;json.load(open('$F'))" 2>/dev/null || { log "crons.json 깨짐 — 다시 저장"; rm -f $F; exit 0; }
cp $F $D/crons.last.json; touch $D/.cleared
send "/clear"; sleep 6
send "[자동 /clear 뒤 첫 지시 — session_autoclear.sh] 대화가 방금 비워졌다. (1) CronList를 본다. (2) $D/crons.last.json 의 항목마다 같은 prompt cron이 없으면 CronCreate로 다시 건다(recurring false인 1회성은 그 시각이 아직 안 지났을 때만). (3) 이어 갈 맥락은 레포 CLAUDE.md·handoff·job 파일에서 필요할 때만 읽는다. (4) 다른 일은 하지 말고 '재시작 완료 — cron N개' 한 줄로 끝."
rm -f $F; log "cleared"
