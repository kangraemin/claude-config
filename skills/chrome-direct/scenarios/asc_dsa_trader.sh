#!/bin/bash
# ASC 비즈니스 > EU 디지털 서비스법(DSA) 거래자 선언 (2026-10-31 끝까지 검증: DSA 상태 '심사 중').
# 사용: asc_dsa_trader.sh [문자인증번호]  (이메일 코드는 Gmail 'Apple 확인 코드'를 읽어 스스로 넣고, 문자 코드는 인자로 받는다)   전제: Chrome Profile 1에 ASC 로그인. 값(주소·이메일)은 오구리웍스 공개 사업자 정보, 전화는 ~/.config/forge-survivor/phone.txt.
# 흐름: 비즈니스 > '규정 준수 요구 사항' > '거래자임' > 주소/전화/이메일 입력(국가 먼저, 재렌더링 때문에 3회 반복) > 이메일 코드(Gmail에서 읽음) > 문자 코드 > 완료.
# 확인 코드 칸은 cross-origin iframe(id.apple.com)이라 JS 불가: 창 맨 앞 → cliclick c:x,y 로 첫 칸 클릭 → chromectl rtype 로 6자리 입력.
#   좌표 = (스크린샷 px /2) → 창 포인트, 첫 칸 약 (367,556) (창 0,30 960x972 기준). 창 크기가 다르면 shot 으로 다시 잰다.
CC=$HOME/.claude/skills/chrome-direct/chromectl.py; T=$(mktemp -d)
J() { printf '%s' "$2" > $T/j.js; tmux -L gh new-session -d -s aa$$ "python3 -c \"
import sys;sys.argv=['x','js',open('$T/j.js').read(),'--match','$1'];exec(open('$CC').read())\" > $T/o 2>&1; tmux -L gh wait-for -S aad$$"; tmux -L gh wait-for aad$$; cat $T/o; }
tmux -L gh new-session -d -s nt$$ "python3 $CC newtab 'https://appstoreconnect.apple.com/business' --profile 'Profile 1' > $T/n 2>&1; tmux -L gh wait-for -S ntd$$"; tmux -L gh wait-for ntd$$
A=id:$(tail -1 $T/n | sed 's/id://'); sleep 10
MCF='const MC=b=>["pointerdown","mousedown","pointerup","mouseup","click"].forEach(n=>b.dispatchEvent(new MouseEvent(n,{bubbles:true,button:0})));'
J $A "(()=>{$MCF MC([...document.querySelectorAll('button')].find(x=>/규정 준수 요구/.test(x.textContent)));return 1})()"; sleep 3
J $A "(()=>{$MCF const d=document.querySelector('[role=dialog]');d.querySelectorAll('input[type=radio]')[0].click();MC([...d.querySelectorAll('button')].find(x=>x.textContent.trim()==='다음'));return 1})()"; sleep 3
PH=$(tr -cd '0-9' < ~/.config/forge-survivor/phone.txt); PH=${PH#82}; PH=${PH#0}
cat > $T/fill.js <<JS
(()=>{const E=[];const g=n=>document.querySelector('[role=dialog]').querySelector('[name="sellerContactInfo.'+n+'"]');
const setI=(n,v)=>{try{const e=g(n);const P=e.tagName==='SELECT'?HTMLSelectElement:HTMLInputElement;Object.getOwnPropertyDescriptor(P.prototype,'value').set.call(e,v);['input','change','blur'].forEach(t=>e.dispatchEvent(new Event(t,{bubbles:true})));}catch(x){E.push(n)}};
const selT=(n,t)=>{try{const e=g(n);setI(n,[...e.options].find(x=>x.text.trim().startsWith(t)).value)}catch(x){E.push(n)}};
selT('address.country','대한민국');
setI('address.addressLine1','18 Eonju-ro 134-gil, Gangnam-gu');
setI('address.addressLine2','5F Ga-29, Sinseung Bldg, Nonhyeon-dong');
setI('address.city','Seoul');setI('address.regionText','Seoul');setI('address.postalCode','06061');
selT('phoneInternationalCountryCode','+82');setI('phoneNumber','$PH');setI('email','remin1994@gmail.com');
return 'err:'+E.join(',')})()
JS
for i in 1 2 3 4; do J $A "$(cat $T/fill.js)"; done
J $A "(()=>{$MCF MC([...document.querySelector('[role=dialog]').querySelectorAll('button')].find(x=>x.textContent.trim()==='다음'));return 1})()"; sleep 5
SMS=$1; CODE_CLICK="cliclick c:367,556"
rtype_code() { tmux -L gh new-session -d -s rc$$ "python3 $CC shot $T/s.png --match $A >/dev/null 2>&1; $CODE_CLICK; sleep 1; python3 $CC rtype --value $1; tmux -L gh wait-for -S rcd$$"; tmux -L gh wait-for rcd$$; }
# 이메일 코드: Gmail MCP/Chrome Gmail 탭에서 noreply@apple.com 'Apple 확인 코드' 6자리를 읽어 EMAIL_CODE 로 넘긴다.
[ -n "$EMAIL_CODE" ] && { rtype_code $EMAIL_CODE; sleep 6; }
[ -n "$SMS" ] && { rtype_code $SMS; sleep 6; }
# 확인 문서: 언어 한국어 → 이름 확인 문서 = 사업자등록증.pdf → 주소 확인 문서 = 같은 PDF → 연락처 확인 '확인'
NX="(()=>{$MCF const d=document.querySelector('[role=dialog]');const b=[...d.querySelectorAll('button')].find(x=>/^(다음|확인)\$/.test(x.textContent.trim()));if(b&&!b.disabled)MC(b);return 1})()"
J $A "(()=>{$MCF const d=document.querySelector('[role=dialog]');MC([...d.querySelectorAll('button')].find(x=>x.textContent.trim()==='선택'));return 1})()"; sleep 1
J $A "(()=>{$MCF const d=document.querySelector('[role=dialog]');MC([...d.querySelectorAll('button')].find(x=>x.textContent.trim()==='한국어'));return 1})()"; sleep 1
J $A "$NX"; sleep 3
for i in 1 2; do python3 $CC upload ~/Downloads/oguri-biz/사업자등록증.pdf --match $A; sleep 4; J $A "$NX"; sleep 4; done
J $A "$NX"; sleep 6
J $A '(()=>document.body.innerText.match(/디지털 서비스법[\s\S]{0,80}/)?.[0]||"CHECK")()'
