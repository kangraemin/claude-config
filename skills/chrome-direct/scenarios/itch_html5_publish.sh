#!/bin/bash
# itch.io HTML5 게임 올리기·설정·공개 (2026-10-31 '이게 되네'로 검증).
# 사용: itch_html5_publish.sh <빌드폴더|zip> <user/slug> <edit_id> [--cover x.png] [--shots "a.jpg b.jpg"] [--w 540 --h 960 --portrait] [--publish]
#        [--key-env BIZ_ITCH_API_KEY] [--no-push] [--userversion 6b29dbd] [--match id:<탭id>]
# 계정: 사업자 게임은 oguriworks(Chrome Profile 5, 키 ~/.claude/sns.env BIZ_ITCH_API_KEY). ITCH_API_KEY는 개인 kangraemin.
# 새 페이지는 itch_new_project.py로 먼저 만든다(제목·슬러그·종류·설명·태그·AI 공개). 키는 Settings > API keys(sudo 비번 BIZ_ITCH_PW)에서 발급.
# 전제: ~/.claude/.env 에 ITCH_API_KEY, Chrome에 itch 로그인 탭(--match 기본 itch.io). 이메일 미인증이면 butler가 거부한다 →
#   gmail_code.py "from:itch.io verify" --link verify-email --account <메일> 로 링크를 받아 열고 'Confirm email verification'을 누른다.
# 주의: 'Kind of project'는 selectize 위젯이라 숨은 select 값이 아니라 드롭다운 .option[data-value=html]을 mousedown해야 바뀐다.
#   파일 선택 버튼은 HTMLInputElement.click을 가로채 대화창 없이 input만 만든 뒤 chromectl upload로 넣는다.
set -e
DIR=$1; TARGET=$2; EID=$3; shift 3
W=540; H=960; ORI=portrait; PUB=0; COVER=; SHOTS=; M=itch.io; KEYENV=ITCH_API_KEY; NOPUSH=0; UV=
while [ $# -gt 0 ]; do case $1 in --cover) COVER=$2; shift;; --shots) SHOTS=$2; shift;; --w) W=$2; shift;; --h) H=$2; shift;; --landscape) ORI=landscape;; --portrait) ORI=portrait;; --publish) PUB=1;; --match) M=$2; shift;; --key-env) KEYENV=$2; shift;; --no-push) NOPUSH=1;; --userversion) UV=$2; shift;; esac; shift; done
CC="python3 $HOME/.claude/skills/chrome-direct/chromectl.py"
KEY=$(grep -h "^$KEYENV=" ~/.claude/.env ~/.claude/sns.env 2>/dev/null | head -1 | cut -d= -f2- | sed -E "s/^[\"']//; s/[\"']\$//")
BUTLER=${BUTLER:-$HOME/.local/butler/butler}
[ $NOPUSH = 1 ] || BUTLER_API_KEY=$KEY $BUTLER push "$DIR" "$TARGET:html5" ${UV:+--userversion $UV}
$CC js "location.href='https://itch.io/game/edit/$EID';1" --match $M >/dev/null; sleep 6
$CC js "var o=[...document.querySelectorAll('.game_type_picker .selectize-dropdown .option')];var h=o.find(x=>x.getAttribute('data-value')=='html');if(h){h.dispatchEvent(new MouseEvent('mousedown',{bubbles:true}));h.click()}1" --match $M >/dev/null; sleep 2
$CC js "function sv(n,v){var e=document.querySelector('[name=\"'+n+'\"]');if(!e)return;e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}
document.querySelectorAll('input[type=checkbox][name^=\"upload[\"][name\$=\"[embed]\"]').forEach(e=>{if(!e.checked)e.click()});
sv('embed[width]','$W');sv('embed[height]','$H');
['embed[mobile_friendly]','embed[fullscreen]'].forEach(n=>{var e=document.querySelector('[name=\"'+n+'\"]');if(e&&!e.checked)e.click()});
sv('embed[orientation]','$ORI');
if(!window.__pc){window.__pc=HTMLInputElement.prototype.click;HTMLInputElement.prototype.click=function(){if(this.type=='file'){if(!this.isConnected){this.style.display='none';document.body.appendChild(this)}return}return window.__pc.call(this)}};1" --match $M >/dev/null
if [ -n "$COVER" ]; then
  $CC js "document.querySelectorAll('input[type=file]').forEach(x=>x.remove());[...document.querySelectorAll('button')].find(x=>/Upload Cover Image|Replace Cover/i.test(x.innerText)).click();1" --match $M >/dev/null
  $CC upload "$COVER" --match $M; sleep 6
fi
for s in $SHOTS; do
  $CC js "document.querySelectorAll('input[type=file]').forEach(x=>x.remove());document.querySelector('.add_screenshot_btn').click();1" --match $M >/dev/null
  $CC upload "$s" --match $M; sleep 8
done
[ $PUB = 1 ] && $CC js "document.querySelector('[name=\"game[published]\"][value=published]').click();1" --match $M >/dev/null
$CC js "[...document.querySelectorAll('button')].find(x=>/^Save/.test(x.innerText.trim())).click();1" --match $M >/dev/null; sleep 7
$CC js "'type='+document.querySelector('[name=\"game[type]\"]').value+' size='+document.querySelector('[name=\"embed[width]\"]')?.value+'x'+document.querySelector('[name=\"embed[height]\"]')?.value+' pub='+document.querySelector('[name=\"game[published]\"]:checked').value+' shots='+document.querySelectorAll('[class*=screenshot] img').length" --match $M
echo "RESULT: OK https://${TARGET%%/*}.itch.io/${TARGET##*/}"
