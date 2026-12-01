#!/bin/bash
# Firebase 프로젝트에 GA 켜기 + Google Play 연결 + AdMob 앱(Android·iOS)을 Firebase에 연결 (2026-10-31 '이게 되네'로 검증).
# 사용: firebase_ga_admob_link.sh <firebase_project_id> <ga_account_name> <admob_android_app_num> <package> [--ios <admob_ios_app_num> <bundle>]
#   예: firebase_ga_admob_link.sh forge-survivor-app Kangraemin 3022431264 com.kangraemin.forgesurvivor --ios 4160253116 com.kangraemin.forgesurvivor
# 전제: Chrome(Profile 1)에 Firebase·AdMob 로그인. Firebase에 Android/iOS 앱이 이미 있음. Play Console에 같은 패키지 앱이 있음.
# 알게 된 것:
#   - chromectl js에 JS를 셸 인자로 넘기면(%q 이스케이프) 'utf-8 decode' FAIL이 난다 → JS를 파일로 두고 python에서 open().read()로 넘긴다.
#   - cliclick 실제 클릭은 접근성 권한이 없어 안 먹는다. 전부 JS 이벤트로 한다.
#   - Firebase(Angular): '사용 설정' 링크는 chromectl press로, GA 계정 선택은 #createProjectAnalyticsAccountInput 버튼에 mouse 이벤트 → .cdk-overlay-container 안 계정명 버튼 클릭.
#   - Google Play 연결 화면은 토글 3개(role=switch)를 켜야 'Google Play에 연결'이 활성화된다.
#   - AdMob(ACX): 행 펼침은 expand_more의 [role=button]에 mouse 이벤트, 토글은 material-toggle [role=button].
#     material-dropdown-select는 마우스 이벤트로 안 열리고, 내부 .button에 focus 후 Enter/Space/ArrowDown 키 이벤트로 열린다.
set -e
PROJ=$1; GA=$2; AAPP=$3; PKG=$4; IAPP=; BUNDLE=
[ "$5" = "--ios" ] && IAPP=$6 && BUNDLE=$7
CC=$HOME/.claude/skills/chrome-direct/chromectl.py
T=$(mktemp -d)
J() { printf '%s' "$2" > $T/j.js; tmux -L gh new-session -d -s fgl$$ "python3 -c \"
import sys;sys.argv=['x','js',open('$T/j.js').read(),'--match','$1'];exec(open('$CC').read())\" > $T/o 2>&1; tmux -L gh wait-for -S fgld$$"; tmux -L gh wait-for fgld$$; cat $T/o; }
NT() { tmux -L gh new-session -d -s fgn$$ "python3 $CC newtab '$1' --profile 'Profile 1' > $T/n 2>&1; tmux -L gh wait-for -S fgnd$$"; tmux -L gh wait-for fgnd$$; tail -1 $T/n; }
PR() { tmux -L gh new-session -d -s fgp$$ "python3 $CC press --match '$1' --text '$2' > /dev/null 2>&1; tmux -L gh wait-for -S fgpd$$"; tmux -L gh wait-for fgpd$$; }
MC='["pointerdown","mousedown","pointerup","mouseup","click"].forEach(n=>b.dispatchEvent(new MouseEvent(n,{bubbles:true,button:0})))'

# 1) Firebase GA 켜기
F=$(NT "https://console.firebase.google.com/u/0/project/$PROJ/settings/integrations"); sleep 8
if J $F '(()=>/관리/.test([...document.querySelectorAll("a,button")].map(x=>x.textContent).join("|"))?"on":"off")()' | grep -q off; then
  PR $F '사용 설정'; sleep 4
  J $F "(()=>{const b=document.querySelector('#createProjectAnalyticsAccountInput');$MC;return 1})()"; sleep 2
  J $F "(()=>{const b=[...document.querySelectorAll('.cdk-overlay-container button')].find(x=>x.textContent.trim()==='$GA');$MC;return 1})()"; sleep 2
  J $F "(()=>{const b=[...document.querySelectorAll('button')].filter(x=>/애널리틱스 사용 설정/.test(x.textContent)).pop();b.click();return 1})()"; sleep 25
  J $F '(()=>{const b=[...document.querySelectorAll("button")].find(x=>x.textContent.trim()==="완료");b&&b.click();return 1})()'; sleep 3
fi
echo "GA: $(J $F '(()=>/Google Analytics SDK|관리/.test(document.body.innerText)?"OK":"CHECK")()')"

# 2) Google Play 연결
J $F "(()=>{location.href='/u/0/project/$PROJ/settings/integrations/play';return 1})()" >/dev/null; sleep 8
if J $F '(()=>/Google Play에 연결/.test(document.body.innerText)?"todo":"done")()' | grep -q todo; then
  J $F '(()=>{const b=[...document.querySelectorAll("button")].find(x=>x.textContent.trim()==="다음");b&&b.click();return 1})()'; sleep 3
  J $F '(()=>{document.querySelectorAll("[role=switch]").forEach(x=>{if(x.getAttribute("aria-checked")!=="true")x.click()});[...document.querySelectorAll("button")].find(x=>x.textContent.trim()==="Google Play에 연결").click();return 1})()'; sleep 15
fi
echo "PLAY: $(J $F '(()=>/연결됨/.test(document.body.innerText)?"OK":"CHECK")()')"

# 3) AdMob 앱 → Firebase 연결 (Android, iOS)
A=$(NT "https://admob.google.com/v2/apps/$AAPP/settings"); sleep 8
J $A "(()=>{const b=[...document.querySelectorAll('a,button,material-button')].find(x=>x.textContent.trim()==='연결된 서비스 관리하기');b.click();return 1})()"; sleep 10
link() { local plat=$1 id=$2
  J $A "(()=>{const e=[...document.querySelectorAll('*')].filter(x=>x.children.length===0&&x.textContent.trim()==='expand_more').find(x=>/$plat/.test(x.closest('[role=row]')?.innerText||''));const r=e.closest('[role=row]');if(/연결됨/.test(r.innerText))return 'already';const b=e.closest('[role=button]')||e;$MC;return 1})()" | grep -q already && { echo "$plat: already"; return; }
  sleep 3
  J $A "(()=>{const t=[...document.querySelectorAll('material-toggle')].find(x=>!x.className.includes('checked'));const b=t.querySelector('[role=button]')||t;$MC;return 1})()"; sleep 3
  J $A "(()=>{const i=document.querySelector('material-dialog input');i.focus();Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(i,'$id');['input','change','keyup','blur'].forEach(n=>i.dispatchEvent(new Event(n,{bubbles:true})));return 1})()"; sleep 1
  J $A "(()=>{const b=[...document.querySelectorAll('material-button,button')].filter(x=>x.textContent.trim()==='확인').pop();$MC;return 1})()"; sleep 5
  J $A '(()=>{const t=[...document.querySelectorAll("material-dialog dropdown-button")][1].querySelector(".button");t.focus();for(const k of [["Enter",13],[" ",32],["ArrowDown",40]])for(const ty of ["keydown","keypress","keyup"])t.dispatchEvent(new KeyboardEvent(ty,{key:k[0],keyCode:k[1],which:k[1],bubbles:true}));return 1})()'; sleep 3
  J $A "(()=>{const o=[...document.querySelectorAll('[role=option]')].find(x=>x.innerText.trim().startsWith('$PROJ'.replace(/-app\$/,''))||x.innerText.includes('$PROJ'));const b=o;$MC;return 1})()"; sleep 3
  for t in '앱 연결' '다음' '사용 설정'; do J $A "(()=>{const b=[...document.querySelectorAll('material-dialog material-button')].find(x=>x.textContent.trim()==='$t');if(b){$MC}return 1})()"; sleep 5; done
}
link Android $PKG
[ -n "$IAPP" ] && link iOS $BUNDLE
J $A '(()=>{const t=document.body.innerText;const i=t.indexOf("앱 연결 관리");return t.slice(i,i+300).replace(/\n/g," ")})()'
rm -rf $T
