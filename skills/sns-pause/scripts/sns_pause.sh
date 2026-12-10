#!/bin/bash
# CLAUDE_P_MAX=0
# 사용: sns_pause.sh status | stop <reply|kin|all> | start <reply|kin|all>
# my-sns watch_3h 루프(3시간마다 크롬을 켜는 자동 댓글)를 갈래별로 멈추고 다시 켠다.
#   reply = 스레드·X(트위터) 답글 + 스레드 맞팔   → ~/.cache/sns-reply-paused
#   kin   = 네이버 지식iN 답변(일반·꿈해몽·일본)   → ~/.cache/sns-kin-paused
# 루프·cron 감시(watch3h_guard.sh)는 그대로 두고, 루프가 회차마다 이 파일을 보고 건너뛴다(재부팅해도 유지).
# 멈출 때 지금 달고 있는 답글 프로세스도 끈다.
set -u
C=$HOME/.cache
f_of() { case "$1" in reply) echo "$C/sns-reply-paused";; kin) echo "$C/sns-kin-paused";; esac; }
lanes() { [ "$1" = all ] && echo "reply kin" || echo "$1"; }
pat_of() { case "$1" in reply) echo "x_reply.py|th_reply.py|th_followback.py|x_search.py|th_search.py";; kin) echo "kin_answer.py|kin_search.py|kin_fresh.py";; esac; }
show() { for l in reply kin; do f=$(f_of $l); if [ -e "$f" ]; then echo "$l: 멈춤 ($(head -1 "$f"))"; else echo "$l: 켜짐"; fi; done; }
cmd=${1:-status}; tgt=${2:-}
case "$cmd" in
  status) show ;;
  stop|start)
    case "$tgt" in reply|kin|all) ;; *) echo "갈래: reply | kin | all"; exit 2;; esac
    for l in $(lanes "$tgt"); do
      if [ "$cmd" = stop ]; then
        echo "$(date '+%m-%d %H:%M') 사용자 요청으로 멈춤" > "$(f_of $l)"
        pkill -f "$(pat_of $l)" 2>/dev/null && echo "$l: 돌던 작업 끔"
      else
        rm -f "$(f_of $l)"
      fi
    done
    show ;;
  *) echo "사용: sns_pause.sh status | stop <reply|kin|all> | start <reply|kin|all>"; exit 2;;
esac
pgrep -f "watch_3h.py loop" >/dev/null && echo "RESULT: OK (루프 살아 있음, 다음 회차부터 적용)" || echo "RESULT: OK (루프 꺼져 있음, cron 감시가 10분 안에 다시 켬)"
