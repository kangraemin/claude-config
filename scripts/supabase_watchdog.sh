#!/bin/bash
# 먹맵 등이 함께 쓰는 Supabase DB가 멈추면(db/rest UNHEALTHY) 재시작 API를 대신 부른다.
# 크론 5분마다. 연속 2번(약 10분) 멈춰 있을 때만, 직전 재시작 뒤 30분이 지났을 때만 재시작한다.
# 시험: FAKE_UNHEALTHY=1 DRY_RUN=1 bash supabase_watchdog.sh
set -u
ENV_FILE=/Users/ram/programming/vibecoding/mukmap/.env.local
DIR="$HOME/.cache/supabase-watchdog"
LOG="$DIR/watchdog.log"
NEED=2
COOLDOWN=1800
mkdir -p "$DIR"
log() { echo "$(date '+%F %T') $*" >> "$LOG"; }

URL=$(grep -E '^NEXT_PUBLIC_SUPABASE_URL=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"')
REF=$(echo "$URL" | sed -E 's#https://([^.]*)\..*#\1#')
[ -n "$REF" ] || { log "ERROR ref 없음"; exit 1; }
T=$(security find-generic-password -s "Supabase CLI" -w 2>/dev/null)
case "$T" in go-keyring-base64:*) T=$(echo "${T#go-keyring-base64:}" | base64 -d);; esac
# 크론에선 키체인이 안 열린다 → 권한 600 파일에 옮겨 둔 토큰을 쓴다
[ -n "$T" ] || T=$(cat "$DIR/token" 2>/dev/null)
[ -n "$T" ] || { log "ERROR 키체인 토큰 없음"; exit 1; }

if [ "${FAKE_UNHEALTHY:-}" = 1 ]; then
  BODY='[{"name":"db","healthy":false}]'
else
  BODY=$(curl -s -m 30 "https://api.supabase.com/v1/projects/$REF/health?services=db&services=rest" -H "Authorization: Bearer $T")
fi
# 관리 API 자체가 안 되면(인터넷 끊김 등) 판단하지 않는다
STATE=$(echo "$BODY" | python3 -c 'import json,sys
try: d=json.load(sys.stdin)
except Exception: print("unknown"); sys.exit()
print("ok" if isinstance(d,list) and d and all(s.get("healthy") for s in d) else ("bad" if isinstance(d,list) and d else "unknown"))')
CNT_FILE="$DIR/unhealthy_count"; LAST_FILE="$DIR/last_restart"
case "$STATE" in
  ok) echo 0 > "$CNT_FILE"; exit 0 ;;
  unknown) log "UNKNOWN 상태 응답: ${BODY:0:120}"; exit 0 ;;
esac
CNT=$(( $(cat "$CNT_FILE" 2>/dev/null || echo 0) + 1 )); echo "$CNT" > "$CNT_FILE"
log "UNHEALTHY $CNT/$NEED: ${BODY:0:160}"
[ "$CNT" -ge "$NEED" ] || exit 0
NOW=$(date +%s); LAST=$(cat "$LAST_FILE" 2>/dev/null || echo 0)
if [ $((NOW - LAST)) -lt $COOLDOWN ]; then log "SKIP 재시작 후 $((NOW - LAST))초밖에 안 지남"; exit 0; fi
if [ "${DRY_RUN:-}" = 1 ]; then log "DRY_RUN 재시작했을 것"; exit 0; fi
CODE=$(curl -s -o /dev/null -w '%{http_code}' -m 60 -X POST "https://api.supabase.com/v1/projects/$REF/restart" -H "Authorization: Bearer $T")
echo "$NOW" > "$LAST_FILE"; echo 0 > "$CNT_FILE"
log "RESTART http=$CODE"
osascript -e "display notification \"Supabase DB가 멈춰 재시작했어요 (http $CODE)\" with title \"DB 감시\"" 2>/dev/null
exit 0
