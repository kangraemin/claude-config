#!/bin/bash
# [제출] 대전사회혁신센터(commonz042.kr) 공모사업 신청 — 브라우저 없이 curl로 로그인·토큰·신청서 업로드.
# 사용: commonz042_apply.sh <program_wr> <file1> <file2> [--submit]
#   ~/.claude/.env DJSI_ID/DJSI_PW, 이름·연락처는 개인정보.md. --submit 없으면 신청 이력 조회만.
#   김은미: WHO=kim commonz042_apply.sh ... (DJSI_ID_KIM/DJSI_PW_KIM, 개인정보-김은미.md, 메일·성별·연령대도 그 파일에서)
# 교훈(2026-11-09): write_update.php 업로드가 불안정 — 크기와 무관하게 SSL 'bad record mac'으로 끊기거나('완료' alert 뒤) 첨부가 반영 안 됨.
# 끊기면 기존 첨부 삭제만 반영될 수 있으니 수정(w=u)으로 교체하지 말고, 끝나면 lookup·수정화면 파일 목록으로 꼭 확인. 수정용: upd.py 방식(로그인→write.php?w=u uid→write_token→bf_file[i]+bf_file_del[i]).
#   끊긴 시도도 세션에 ss_datetime이 남아 같은 세션 재시도는 '너무 빠른 시간' → 새 로그인(쿠키)로 다시.
#   결과 확인은 client_apply_lookup.php(org_name=이름, tel=숫자만) {"exists":true}.
set -e
set -a; source ~/.claude/.env; set +a
WR=$1; F1=$2; F2=$3; SUBMIT=$4
B=https://www.commonz042.kr/bbs; J=$(mktemp)
if [ "$WHO" = "kim" ]; then INFO=~/Documents/oguri-works/개인정보-김은미.md; DJSI_ID=$DJSI_ID_KIM; DJSI_PW=$DJSI_PW_KIM; else INFO=~/Documents/oguri-works/개인정보.md; fi
eval "$(python3 "$(dirname "$0")/commonz042_info.py" "$INFO")"
[ -n "$DJSI_ID" ] && [ -n "$EM" ] && [ -n "$SX" ] || { echo "RESULT: BLOCKED 계정·메일·성별 빈칸"; exit 1; }
lookup(){ curl -s -b $J -X POST --data-urlencode "org_name=$NM" -d "tel=$PH&program_bo=public_apply&program_wr=$WR" $B/client_apply_lookup.php; echo; }
curl -s -c $J -b $J $B/login.php -o /dev/null
curl -s -c $J -b $J -X POST --data-urlencode "mb_id=$DJSI_ID" --data-urlencode "mb_password=$DJSI_PW" -d "url=%2F" $B/login_check.php -o /dev/null
echo "lookup before: $(lookup)"
[ "$SUBMIT" = "--submit" ] || exit 0
lookup | grep -q '"exists":true' && { echo "RESULT: ALREADY_APPLIED"; exit 0; }
for f in "$F1" "$F2"; do [ $(stat -f%z "$f") -lt 1000000 ] || { echo "RESULT: FAILED $f >= 1MB"; exit 1; }; done
W=$(curl -s -c $J -b $J "$B/write.php?bo_table=client_apply&program_bo=public_apply&program_wr=$WR")
UID_=$(echo "$W" | grep -oE 'name="uid" value="[0-9]+"' | grep -oE '[0-9]+')
fld(){ echo "$W" | python3 -c "import sys,re,html;h=sys.stdin.read();m=re.search(r'name=\"$1\"[^>]*value=\"([^\"]*)\"',h);print(html.unescape(m.group(1)) if m else '')"; }
TOK=$(curl -s -c $J -b $J -X POST -d "bo_table=client_apply" $B/write_token.php | python3 -c "import json,sys;print(json.load(sys.stdin)['token'])")
curl -sS --http1.1 -c $J -b $J -e "$B/write.php?bo_table=client_apply&program_bo=public_apply&program_wr=$WR" \
 -F "token=$TOK" -F "uid=$UID_" -F "w=" -F "bo_table=client_apply" -F "wr_id=0" -F "wr_content=client_apply" \
 -F "ca_prog_bo=public_apply" -F "ca_prog_wr=$WR" -F "wr_subject=$(fld wr_subject)" -F "bai_1=$(fld bai_1)" -F "bai_2=$(fld bai_2)" -F "bai_3=$(fld bai_3)" \
 -F "wr_name=$NM" -F "wr_extra=개인" -F "wr_address=$AG" -F "channel=대전사회혁신센터 공식 홈페이지" -F "tel=$PH" -F "sex=$SX" -F "wr_email=$EM" \
 -F "bf_file[0]=@$F1" -F "bf_content[0]=" -F "bf_file[1]=@$F2" -F "bf_content[1]=" \
 $B/write_update.php -o ${OUT:-/tmp}/commonz_wu.html -w "HTTP %{http_code}\n" || echo "curl error $?"
grep -oE 'alert\("[^"]*"\)' ${OUT:-/tmp}/commonz_wu.html 2>/dev/null | head -2 || true
sleep 2; R=$(lookup); echo "lookup after: $R"
echo "$R" | grep -q '"exists":true' && echo "RESULT: OK" || echo "RESULT: FAILED"
