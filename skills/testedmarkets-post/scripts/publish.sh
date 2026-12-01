#!/bin/bash
# testedmarkets.com 글 손으로 올리기. 검증을 통과해야만 상용 배포한다.
# 사용:
#   publish.sh verify  <slug> <원본파일...>   # 숫자 대조·제목/설명 길이·미발행 글 섞임·타입검사·상용 빌드 → 통과 도장
#   publish.sh publish <slug>                 # 도장이 지금 글과 같을 때만: 커밋된 상태 확인 → 상용 배포 → 200 → SEO 점검 → 구글·빙 색인 요청 → 텔레그램
# 독립 퇴고(SKILL.md 4-2)는 verify 전에 끝낸다. verify는 기계로 잴 수 있는 것만 잰다.
# 숫자 대조에서 숫자가 아닌 것(S&P 500, 95% 범위, 차트 높이)은 ALLOW="500 95 220" 처럼 넘긴다.
set -u
REPO=$HOME/programming/vibecoding/수익형블로그
SK=$HOME/.claude/skills/testedmarkets-post
STAMPS=$HOME/.cache/testedmarkets-auto/verified
mkdir -p "$STAMPS"
CMD=${1:?verify|publish}; SLUG=${2:?slug}; shift 2
cd "$REPO" || exit 2
F=src/content/tests/$SLUG.mdx; [ -f "$F" ] || F=src/content/tests/$SLUG.md
[ -f "$F" ] || { echo "FAIL 글 없음 $SLUG"; exit 2; }
hash_of() { shasum "$F" | cut -c1-40; }
fail() { echo "FAIL $*"; exit 3; }

if [ "$CMD" = verify ]; then
  [ $# -ge 1 ] || fail "원본 파일을 하나 이상 줘야 한다"
  grep -q '^draft: true' "$F" && fail "draft: true 가 남아 있다"
  # 1) 제목(사이트 꼬리 ' — Tested Markets' 17자 포함 70자 이하)·설명 40~170자
  python3 - "$F" <<'EOF' || exit 3
import re,sys
s=open(sys.argv[1]).read()
t=re.search(r'^title: "(.*)"',s,re.M).group(1); d=re.search(r'^description: "(.*)"',s,re.M).group(1)
ok=True
if len(t)+17>70: print(f"FAIL 제목 {len(t)}자 + 꼬리 17 = {len(t)+17} > 70"); ok=False
if not 40<=len(d)<=170: print(f"FAIL 설명 {len(d)}자 (40~170)"); ok=False
print(f"제목 {len(t)+17}자, 설명 {len(d)}자"); sys.exit(0 if ok else 1)
EOF
  # 2) 초안이 아닌 다른 글은 전부 이미 상용에 떠 있어야 한다(안 올리기로 한 글이 같이 나가는 것 막기)
  for g in src/content/tests/*.md*; do
    s=$(basename "${g%.*}"); [ "$s" = "$SLUG" ] && continue
    grep -q '^draft: true' "$g" && continue
    c=$(curl -s -o /dev/null -w '%{http_code}' "https://testedmarkets.com/tests/$s")
    [ "$c" = 200 ] || fail "$s 가 초안이 아닌데 상용에 없다($c). 같이 올라간다 — draft: true 로 돌리거나 함께 검증"
  done
  # 3) 숫자 대조
  OUT=$(python3 "$SK/scripts/claims_check.py" "$F" "$@" 2>&1)
  LEFT=$(echo "$OUT" | grep -E '^\s+L[0-9]+' | awk '{print $2}' | sort -u)
  for a in ${ALLOW:-}; do LEFT=$(echo "$LEFT" | grep -vx "$a"); done
  LEFT=$(echo "$LEFT" | grep -v '^$' || true)
  [ -z "$LEFT" ] || { echo "$OUT" | tail -30; fail "원본에 없는 숫자: $(echo $LEFT)"; }
  # 3-1) AI 티 표현·문장 통계
  python3 "$SK/scripts/ai_tell_check.py" "$F" | grep -E "HIT|FAIL|결과" ; python3 "$SK/scripts/ai_tell_check.py" "$F" >/dev/null || fail "AI 티 검사"
  # 4) 타입검사·상용 빌드에 글이 들어가는지
  npm run check 2>&1 | grep -q "0 errors" || fail "타입 검사"
  npm run build:prod >/dev/null 2>&1 || fail "상용 빌드"
  ls dist/tests/$SLUG* >/dev/null 2>&1 || fail "상용 빌드에 글 없음"
  grep -rl "Draft — preview only" dist >/dev/null && fail "상용 빌드에 초안 섞임"
  hash_of > "$STAMPS/$SLUG"
  echo "RESULT: VERIFIED $SLUG (도장 $STAMPS/$SLUG)"; exit 0
fi

if [ "$CMD" = publish ]; then
  [ -f "$STAMPS/$SLUG" ] && [ "$(cat "$STAMPS/$SLUG")" = "$(hash_of)" ] || fail "verify 도장이 없거나 그 뒤 글이 바뀌었다 — verify 부터"
  git diff --quiet HEAD -- "$F" || fail "글이 커밋되지 않았다"
  npm_config_yes=true bash scripts/deploy.sh prod </dev/null >/tmp/tm_deploy.log 2>&1 || { tail -20 /tmp/tm_deploy.log; fail "배포"; }
  URL="https://testedmarkets.com/tests/$SLUG"; sleep 30
  c=$(curl -s -o /dev/null -w '%{http_code}' "$URL"); [ "$c" = 200 ] || fail "공개 주소 $c"
  AUDIT=$(python3 "$HOME/.claude/skills/seo-geo-audit/scripts/audit.py" https://testedmarkets.com 2>&1 | grep -E "^결과|FAIL|WARN" | head -5)
  echo "$AUDIT"
  P=$HOME/.cache/testedmarkets-auto/gsc_pending.txt; touch "$P"; echo "$URL" >> "$P"
  python3 "$HOME/.config/claude-accounts/personal/skills/site-launch/scripts/gsc_request_index.py" https://testedmarkets.com/ $(sort -u "$P") 2>&1 | grep RESULT
  set -a; . "$HOME/.claude/.env"; set +a
  curl -s -X POST "https://ssl.bing.com/webmaster/api.svc/json/SubmitUrlBatch?apikey=$BING_WEBMASTER_API_KEY" -H 'Content-Type: application/json' \
    -d "{\"siteUrl\":\"https://testedmarkets.com/\",\"urlList\":[\"$URL\"]}" >/dev/null 2>&1
  TITLE=$(sed -nE 's/^title: "(.*)"/\1/p' "$F")
  python3 "$HOME/.claude/scripts/sns_tg.py" done --msg "[업로드 완료] Tested Markets 블로그
- $TITLE
- $URL
- SEO 점검 $(echo "$AUDIT" | grep '^결과' | tail -1)" >/dev/null 2>&1 || true
  echo "RESULT: OK $URL"; exit 0
fi
echo "verify|publish"; exit 1
