#!/bin/bash
# testedmarkets.com 자동 발행 한 회차: claude -p가 주제 고르기~검증된 글·사진을 작업 폴더에 만들고,
# 이 스크립트가 레포에 넣어 검사·커밋·상용 배포·SEO 점검·색인 요청·텔레그램 알림까지 한다.
# 사용: auto_run.sh [YYYY-MM-DD]   (멱등: 그날 pubDate 글이 레포에 있으면 건너뜀)
# CLAUDE_P_MAX=1  (회차당 claude -p 1번. 아래 P_COUNT로 코드에서 막는다)
set -u
CLAUDE_P_MAX=1
P_COUNT=0
DAY=${1:-$(date +%Y-%m-%d)}
SK=$HOME/.claude/skills/testedmarkets-post
REPO=$HOME/programming/vibecoding/수익형블로그
BASE=$HOME/.cache/testedmarkets-auto
WORK=$BASE/$DAY
LOG=$BASE/logs/$DAY.log
CLAUDE="$HOME/.local/bin/claude-account run"   # 선택된 계정으로 돈다(tmux -L gh의 CLAUDE_CONFIG_DIR 고정 문제 회피)
mkdir -p "$WORK" "$BASE/logs"
exec >>"$LOG" 2>&1
echo "== $(date) start $DAY"
tg() { python3 "$HOME/.claude/scripts/sns_tg.py" "$1" --msg "$2" >/dev/null 2>&1 || true; }
trap 'rc=$?; rmdir "$BASE/.lock.d" 2>/dev/null; [ $rc -ge 2 ] && tg ask "[testedmarkets 자동 발행 실패] 코드 $rc ${SLUG:-}
- 로그 $LOG"' EXIT

cd "$REPO" || exit 2
if grep -l "^pubDate: $DAY" src/content/tests/*.md* >/dev/null 2>&1; then echo "RESULT: SKIP 오늘 글 이미 있음"; exit 0; fi
LOCK=$BASE/.lock.d
if ! mkdir "$LOCK" 2>/dev/null; then
  if [ -n "$(find "$LOCK" -mmin +600 2>/dev/null)" ]; then rm -rf "$LOCK"; mkdir "$LOCK"; else echo "RESULT: SKIP 다른 회차 실행 중"; exit 0; fi
fi

# 1) 글 만들기 (claude -p 1회)
if [ ! -f "$WORK/result.json" ]; then
  [ "$P_COUNT" -ge "$CLAUDE_P_MAX" ] && { echo "RESULT: FAIL claude -p 상한"; exit 2; }
  P_COUNT=$((P_COUNT+1))
  PROMPT=$(sed -e "s|{{DAY}}|$DAY|g" -e "s|{{WORK}}|$WORK|g" "$SK/scripts/auto_prompt.md")
  [ "${DRY:-0}" = 1 ] && { echo "RESULT: DRY result.json 없음"; exit 0; }
  (cd "$WORK" && $CLAUDE -p "$PROMPT" --model opus --permission-mode bypassPermissions </dev/null) || echo "claude -p exit $?"
fi
[ -f "$WORK/result.json" ] || { echo "RESULT: FAIL result.json 없음"; exit 3; }
STATUS=$(python3 -c "import json;print(json.load(open('$WORK/result.json'))['status'])")
if [ "$STATUS" = SKIP ]; then
  R=$(python3 -c "import json;print(json.load(open('$WORK/result.json')).get('reason',''))")
  echo "RESULT: SKIP $R"; tg ask "[testedmarkets 자동 발행 건너뜀] $DAY
- $R"; exit 0
fi
SLUG=$(python3 -c "import json;print(json.load(open('$WORK/result.json'))['slug'])")
TITLE=$(python3 -c "import json;print(json.load(open('$WORK/result.json'))['title'])")
[ -f "$WORK/$SLUG.mdx" ] && [ -f "$WORK/$SLUG.jpg" ] || { echo "RESULT: FAIL 글·사진 파일 없음 $SLUG"; exit 3; }
grep -q '^draft: true' "$WORK/$SLUG.mdx" && { echo "RESULT: FAIL draft 남음"; exit 3; }
[ -e "src/content/tests/$SLUG.mdx" ] || [ -e "src/content/tests/$SLUG.md" ] && { echo "RESULT: FAIL 같은 slug 글 있음 $SLUG"; exit 3; }

# 2) 레포에 넣고 검사
git pull --rebase -q || { echo "RESULT: FAIL git pull"; exit 4; }
cp "$WORK/$SLUG.mdx" "src/content/tests/$SLUG.mdx"
cp "$WORK/$SLUG.jpg" "public/images/tests/$SLUG.jpg"
undo() { rm -f "src/content/tests/$SLUG.mdx" "public/images/tests/$SLUG.jpg"; }
DLEN=$(python3 -c "import re;s=open('src/content/tests/$SLUG.mdx').read();print(len(re.search(r'^description: \"(.*)\"',s,re.M).group(1)))")
[ "$DLEN" -ge 40 ] && [ "$DLEN" -le 170 ] || { undo; echo "RESULT: FAIL description $DLEN자"; exit 5; }
npm run check >"$WORK/check.log" 2>&1 && grep -q "0 errors" "$WORK/check.log" || { undo; tail -20 "$WORK/check.log"; echo "RESULT: FAIL 타입 검사"; exit 5; }
npm run build:prod >"$WORK/build.log" 2>&1 || { undo; tail -20 "$WORK/build.log"; echo "RESULT: FAIL 빌드"; exit 5; }
ls dist/tests/$SLUG* >/dev/null 2>&1 || { undo; echo "RESULT: FAIL 빌드에 글 없음"; exit 5; }
[ "${DRY:-0}" = 1 ] && { undo; echo "RESULT: DRY OK $SLUG (커밋·배포 건너뜀)"; exit 0; }

# 3) 커밋·푸시 (글·사진만 개별 add)
git add "src/content/tests/$SLUG.mdx"
git add "public/images/tests/$SLUG.jpg"
git commit -q -m "feat: $TITLE 글 자동 발행

Claude-Session: https://claude.ai/code/session_01HapjVuwcJkW3ud6gAEuZ5z" || { echo "RESULT: FAIL 커밋"; exit 6; }
git push -q || { git pull --rebase -q && git push -q; } || { echo "RESULT: FAIL 푸시"; exit 6; }

# 4) 상용 배포
bash scripts/deploy.sh prod >"$WORK/deploy.log" 2>&1 || { tail -20 "$WORK/deploy.log"; echo "RESULT: FAIL 배포"; exit 7; }
URL="https://testedmarkets.com/tests/$SLUG"
sleep 30
CODE=$(curl -s -o /dev/null -w '%{http_code}' "$URL")
[ "$CODE" = 200 ] || { echo "RESULT: FAIL 공개 주소 $CODE"; exit 7; }

# 5) SEO 점검·색인 요청 (실패해도 발행은 끝난 것으로 둔다)
python3 "$HOME/.claude/skills/seo-geo-audit/scripts/audit.py" https://testedmarkets.com >"$WORK/audit.log" 2>&1
AUDIT=$(grep -E "^결과" "$WORK/audit.log" | tail -1)
PENDING=$BASE/gsc_pending.txt; touch "$PENDING"; echo "$URL" >> "$PENDING"
python3 "$HOME/.config/claude-accounts/personal/skills/site-launch/scripts/gsc_request_index.py" https://testedmarkets.com/ $(sort -u "$PENDING") >"$WORK/gsc.log" 2>&1
grep -E "^RESULT https" "$WORK/gsc.log" | grep -E "요청됨|이미 등록" | awk '{print $2}' > "$WORK/gsc_done.txt"
grep -vxF -f "$WORK/gsc_done.txt" "$PENDING" | sort -u > "$PENDING.new"; mv "$PENDING.new" "$PENDING"
set -a; . "$HOME/.claude/.env"; set +a
curl -s -X POST "https://ssl.bing.com/webmaster/api.svc/json/SubmitUrlBatch?apikey=$BING_WEBMASTER_API_KEY" \
  -H 'Content-Type: application/json' -d "{\"siteUrl\":\"https://testedmarkets.com/\",\"urlList\":[\"$URL\"]}" >"$WORK/bing.log" 2>&1

# 6) 글감 목록에 발행 표시
python3 - "$SK/references/backlog.md" "$SLUG" "$DAY" <<'EOF'
import sys
p, slug, day = sys.argv[1:]
s = open(p, encoding='utf-8').read()
line = f'- [x] {slug} (자동 발행, {day})'
if line not in s:
    s = s.replace('## 발행\n', f'## 발행\n{line}\n', 1)
    open(p, 'w', encoding='utf-8').write(s)
EOF
echo "$DAY $SLUG $URL" >> "$BASE/published.log"

echo "RESULT: OK $URL audit=$AUDIT gsc_pending=$(wc -l < "$PENDING")"
tg done "[업로드 완료] Tested Markets 블로그
- $TITLE
- $URL
- SEO 점검 $AUDIT
- 구글 색인 대기 $(wc -l < "$PENDING" | tr -d ' ')건"
exit 0
