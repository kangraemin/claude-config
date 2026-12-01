#!/bin/bash
# 맥 저장공간 정리. 다시 만들 수 있는 것만 지운다.
# 사용: cleanup.sh          → 미리보기(무엇을 얼마나 지울지)
#       cleanup.sh --apply  → 실제로 지움
# 안 지우는 것: Downloads·Movies·Pictures 개인 파일, ~/.claude/projects, ~/.codex 세션 기록 자체(sqlite 빈 페이지 회수만 함),
#   node_modules, .venv, Unity Library, 손댄 흔적이 있는 worktree, 하루 안에 바뀐 빌드 폴더.
set -u
APPLY=0; [ "${1:-}" = "--apply" ] && APPLY=1
ROOT="${CLEAN_ROOT:-$HOME/programming}"
TOTAL=0

kb() { du -sk "$1" 2>/dev/null | cut -f1; }
free_gb() { df -g /System/Volumes/Data | awk 'NR==2{print $4}'; }
del() {  # del <경로> <이유>
  [ -e "$1" ] || return 0
  local k; k=$(kb "$1"); k=${k:-0}
  [ "$k" -lt 1024 ] && return 0
  TOTAL=$((TOTAL + k))
  printf '%6.1fG  %s  (%s)\n' "$(echo "$k/1048576" | bc -l)" "$1" "$2"
  [ $APPLY = 1 ] && rm -rf "$1"
}

echo "남은 공간: $(free_gb)G   모드: $([ $APPLY = 1 ] && echo 삭제 || echo 미리보기)"

echo "== 1. 다 쓴 에이전트 worktree (변경 없음·2일 지남, 브랜치는 남김)"
while IFS= read -r wt; do
  [ -e "$wt/.git" ] || continue
  age=$(( ( $(date +%s) - $(stat -f %m "$wt") ) / 86400 ))
  [ "$age" -lt 2 ] && continue
  [ -n "$(git -C "$wt" status --porcelain 2>/dev/null)" ] && continue
  k=$(kb "$wt"); TOTAL=$((TOTAL + ${k:-0}))
  printf '%6.1fG  %s  (worktree %d일)\n' "$(echo "${k:-0}/1048576" | bc -l)" "$wt" "$age"
  if [ $APPLY = 1 ]; then main="${wt%%/.claude/worktrees/*}"; git -C "$main" worktree remove "$wt" 2>/dev/null || echo "   실패(그대로 둠)"; fi
done < <(find "$ROOT" -maxdepth 6 -path '*/.claude/worktrees/agent-*' -type d -prune 2>/dev/null)

echo "== 2. 패키지·빌드 캐시"
del "$HOME/.npm/_cacache" "npm 캐시"
del "$HOME/.bun/install/cache" "bun 캐시"
del "$HOME/Library/Caches/pip" "pip 캐시"
del "$HOME/Library/Caches/node-gyp" "node-gyp"
del "$HOME/Library/Caches/Homebrew" "brew 캐시"
del "$HOME/.gradle/daemon" "gradle daemon 로그"
for d in "$HOME"/.gradle/caches/transforms-* "$HOME"/.gradle/caches/build-cache-*; do del "$d" "gradle 변환 캐시"; done
for d in "$HOME"/Library/Developer/Xcode/DerivedData/*; do del "$d" "Xcode DerivedData"; done
del "$HOME/Library/Developer/Xcode/iOS DeviceSupport" "iOS DeviceSupport"
if command -v uv >/dev/null; then
  k=$(kb "$HOME/.cache/uv"); echo "   uv 캐시 $((${k:-0}/1048576))G → $([ $APPLY = 1 ] && echo '정리 시도(다른 uv가 쓰는 중이면 건너뜀)' || echo '--apply 때 uv cache clean')"
  [ $APPLY = 1 ] && UV_LOCK_TIMEOUT=10 uv cache clean >/dev/null 2>&1
fi

echo "== 3. 프로젝트 빌드 결과물·테스트 녹화 (하루 안에 바뀐 건 건너뜀)"
BUILD_LIST=$(mktemp)  # 옛 bash 3.2는 여러 줄 <( … \) …) 를 못 읽어 임시 파일로 받는다(11/28)
find "$ROOT" \( -name node_modules -o -name .git -o -name .venv -o -name venv \) -prune -o -type d \( \
  -name .next -o -name .open-next -o -name .turbo -o -name .parcel-cache -o -name __pycache__ -o -name .pytest_cache \
  -o -name test-results -o -name playwright-report -o -name Logs -o -name DerivedData \) -prune -print 2>/dev/null > "$BUILD_LIST"
while IFS= read -r d; do
  case "$d" in */.claude/worktrees/*) continue;; esac
  case "$d" in */Logs) [ -d "$(dirname "$d")/ProjectSettings" ] || continue;; esac  # Logs는 Unity 프로젝트 것만
  [ -n "$(find "$d" -maxdepth 0 -mtime -1 2>/dev/null)" ] && continue
  del "$d" "빌드·테스트 결과물"
done < "$BUILD_LIST"
while IFS= read -r d; do del "$d" "android 중간 빌드"; done < <(find "$ROOT" \( -name node_modules -o -name .cxx -o -name .git \) -prune -o -type d -path '*/android/app/build' -prune -print 2>/dev/null)
del "$HOME/.maestro/tests" "Maestro 테스트 녹화"

echo "== 4. 지난 세션 임시 폴더 (/private/tmp/claude-*, 3일 지남)"
while IFS= read -r d; do [ -n "$(find "$d" -mtime -3 -print -quit 2>/dev/null)" ] && continue; del "$d" "세션 scratchpad"; done < <(find /private/tmp/claude-* -mindepth 2 -maxdepth 2 -type d -mtime +3 2>/dev/null)
del "$HOME/.Trash" "휴지통"

echo "== 5. 코덱스 sqlite 빈 페이지 회수 (VACUUM + WAL checkpoint, 데이터 삭제 없음)"
for db in "$HOME"/.codex/*.sqlite; do
  [ -f "$db" ] || continue
  before=$(kb "$db"); fl=$(sqlite3 "$db" 'pragma freelist_count;' 2>/dev/null); fl=${fl:-0}
  [ "$fl" -lt 25000 ] && continue   # 빈 페이지 100MB 미만은 건너뜀
  printf '%6.1fG  %s  (빈 페이지 %s개)\n' "$(echo "${before:-0}/1048576" | bc -l)" "$db" "$fl"
  TOTAL=$((TOTAL + fl*4))
  if [ $APPLY = 1 ]; then
    sqlite3 -cmd '.timeout 20000' "$db" 'VACUUM; pragma wal_checkpoint(TRUNCATE);' >/dev/null 2>&1 || echo "   잠겨 있어 건너뜀(코덱스 실행 중)"
  fi
done

echo "== 참고(지우지 않음): node_modules 큰 것 5개"
find "$ROOT" -name node_modules -type d -prune -print0 2>/dev/null | xargs -0 du -sk 2>/dev/null | sort -nr | head -5 | awk '{printf "%6.1fG  %s\n",$1/1048576,$2}'

printf '합계 %.1fG %s\n' "$(echo "$TOTAL/1048576" | bc -l)" "$([ $APPLY = 1 ] && echo 지움 || echo '지울 수 있음 (--apply로 실행)')"
echo "남은 공간: $(free_gb)G"
