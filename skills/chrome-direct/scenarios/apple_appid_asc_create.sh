#!/bin/bash
# Apple Developer App ID 등록 + (계약 업데이트 동의) + App Store Connect 신규 앱 생성 (2026-10-31 '이게 되네'로 검증).
# 사용: apple_appid_asc_create.sh <bundle_id> <ascii_description> <app_name> <sku> [primary_locale_text=한국어]
#   예: apple_appid_asc_create.sh com.kangraemin.forgesurvivor "Forge Survivor" "이게 되네" forgesurvivor001
# 전제: Chrome Profile 1에 Apple Developer 로그인. 결과 마지막 줄: ASC 앱 URL(apps/<id>/...).
# 알게 된 것:
#   - JS를 셸 인자로 넘기면 utf-8 FAIL → JS 파일을 python open().read()로 넘긴다(한글은 JS 안에서 그대로 써도 파일이면 됨).
#   - App ID 폼: 입력은 id=description / id=identifier (name 없음). native setter+input/change/blur 후 Continue 활성화. In-App Purchase는 기본 체크.
#   - 'Apple Developer Program 사용권 계약 업데이트' 배너가 있으면 ASC 신규 앱 제출이 막힌다 → developer.apple.com/account '계약 검토하기' → '동의'.
#   - ASC '신규 앱'은 버튼 클릭 → 메뉴의 '신규 앱'(BUTTON) 다시 클릭 → dialog. select는 HTMLSelectElement value setter + change.
#   - 생성 후 '사용자 액세스 설정을 저장할 수 없습니다' 경고가 떠도 앱은 생성된다(전체 액세스).
set -e
BID=$1; DESC=$2; NAME=$3; SKU=$4; LOC=${5:-한국어}
CC=$HOME/.claude/skills/chrome-direct/chromectl.py
T=$(mktemp -d)
J() { printf '%s' "$2" > $T/j.js; tmux -L gh new-session -d -s aa$$ "python3 -c \"
import sys;sys.argv=['x','js',open('$T/j.js').read(),'--match','$1'];exec(open('$CC').read())\" > $T/o 2>&1; tmux -L gh wait-for -S aad$$"; tmux -L gh wait-for aad$$; cat $T/o; }
tmux -L gh new-session -d -s an$$ "python3 $CC newtab 'https://developer.apple.com/account' --profile 'Profile 1' > $T/n 2>&1; tmux -L gh wait-for -S and$$"; tmux -L gh wait-for and$$; A=$(tail -1 $T/n); sleep 12
MC='["pointerdown","mousedown","pointerup","mouseup","click"].forEach(n=>b.dispatchEvent(new MouseEvent(n,{bubbles:true,button:0})))'
SET='const S=(i,v)=>{i.focus();Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,"value").set.call(i,v);["input","change","blur"].forEach(n=>i.dispatchEvent(new Event(n,{bubbles:true})))};'
# 1) 계약 업데이트 동의(있으면)
if J $A '(()=>/사용권 계약이 업데이트/.test(document.body.innerText)?"yes":"no")()' | grep -q yes; then
  J $A '(()=>{[...document.querySelectorAll("a,button")].find(x=>x.textContent.trim()==="계약 검토하기").click();return 1})()' >/dev/null; sleep 6
  J $A '(()=>{const cb=document.querySelector("[role=dialog] input[type=checkbox]");if(cb&&!cb.checked)cb.click();[...document.querySelectorAll("button")].find(x=>x.textContent.trim()==="동의").click();return 1})()' >/dev/null; sleep 7
  echo "AGREEMENT: accepted"
fi
# 2) App ID
J $A "(()=>{location.href='https://developer.apple.com/account/resources/identifiers/list';return 1})()" >/dev/null; sleep 10
if J $A "(()=>document.body.innerText.includes('$BID')?'have':'no')()" | grep -q have; then echo "APPID: already"; else
  J $A "(()=>{location.href='https://developer.apple.com/account/resources/identifiers/add/bundleId';return 1})()" >/dev/null; sleep 10
  J $A '(()=>{document.querySelector("input[type=radio][value=bundleId]")?.click()||document.querySelector("input[type=radio]").click();[...document.querySelectorAll("button")].find(x=>x.textContent.trim()==="Continue").click();return 1})()' >/dev/null; sleep 5
  J $A '(()=>{const e=[...document.querySelectorAll("*")].find(x=>x.children.length===0&&x.textContent.trim()==="App");let t=e;while(t&&!t.querySelector?.("input"))t=t.parentElement;t.querySelector("input").click();setTimeout(()=>[...document.querySelectorAll("button")].find(x=>x.textContent.trim()==="Continue").click(),500);return 1})()' >/dev/null; sleep 10
  J $A "(()=>{$SET S(document.getElementById('description'),'$DESC');S(document.getElementById('identifier'),'$BID');return 1})()" >/dev/null; sleep 1
  J $A '(()=>{[...document.querySelectorAll("button")].find(x=>x.textContent.trim()==="Continue").click();return 1})()' >/dev/null; sleep 5
  J $A '(()=>{[...document.querySelectorAll("button")].find(x=>x.textContent.trim()==="Register").click();return 1})()' >/dev/null; sleep 8
  echo "APPID: $(J $A "(()=>document.body.innerText.includes('$BID')?'OK':'CHECK')()")"
fi
# 3) ASC 신규 앱
J $A "(()=>{location.href='https://appstoreconnect.apple.com/apps';return 1})()" >/dev/null; sleep 14
J $A "(()=>{const b=[...document.querySelectorAll('button')].find(x=>(x.getAttribute('aria-label')||x.textContent.trim())==='신규 앱');$MC;return 1})()" >/dev/null; sleep 3
J $A "(()=>{const b=[...document.querySelectorAll('button')].filter(x=>x.textContent.trim()==='신규 앱').pop();$MC;return 1})()" >/dev/null; sleep 4
J $A "(()=>{const d=document.querySelector('[role=dialog]');$SET
const SS=(s,p)=>{const o=[...s.options].find(p);Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(s,o.value);s.dispatchEvent(new Event('change',{bubbles:true}))};
const ios=d.querySelector('input[id=\"platformsById.IOS\"]');if(!ios.checked)ios.click();
S(d.querySelector('input[name=name],input[id=name]'),'$NAME');SS(d.querySelector('select[name=primaryLocale],select[id=primaryLocale]'),o=>o.text==='$LOC');
SS(d.querySelector('select[name=bundleId],select[id=bundleId]'),o=>o.text.includes('$BID'));S(d.querySelector('input[name=sku],input[id=sku]'),'$SKU');
(d.querySelector('input[id=userAccessFull]')||[...d.querySelectorAll('input[type=radio]')].pop()).click();
[...d.querySelectorAll('button')].find(x=>x.textContent.trim()==='생성').click();return 1})()" >/dev/null; sleep 10
J $A "(()=>{const b=[...document.querySelectorAll('[role=dialog] button,[role=dialog] a')].find(x=>x.textContent.trim()==='앱 정보로 이동');b&&b.click();return 1})()" >/dev/null; sleep 8
echo "ASC: $(J $A '(()=>location.href)()')"
rm -rf $T
