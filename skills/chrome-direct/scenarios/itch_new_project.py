#!/usr/bin/env python3
"""itch.io 새 HTML5 프로젝트 만들기(초안) — 실제 Chrome 탭에서, 메인 world 주입으로 selectize·redactor까지 채운다.
사용: itch_new_project.py --match id:<탭id> --title T --slug S --short "한 줄" --desc desc.html --tags "a,b,c" [--genre Action] [--ai "graphics,audio,text,code"]
  - 탭은 대상 계정으로 로그인된 프로필(사업자 oguriworks = Profile 5)에서 연다: chromectl open https://itch.io/game/new --profile "Profile 5"
  - 다음 단계: butler push(itch_html5_publish.sh --key-env BIZ_ITCH_API_KEY) → 같은 스크립트로 임베드·표지·스크린샷 → --publish
  - 알게 된 것(11/7):
    * chromectl js는 격리 world라 jQuery/selectize가 안 보인다 → <script> 주입(CSP 허용)하고 결과는 documentElement.dataset으로 받는다.
    * 태그 selectize: 목록에 없는 태그는 addItem이 조용히 무시된다 → setTextboxValue + createItem.
    * 장르(select_input 콤보박스)는 JS click·mousedown 모두 안 먹는다 → rclick으로 열고 press(포인터 시퀀스)로 옵션 선택.
    * 표지 업로드가 한 번에 안 붙을 때가 있다 → cover_image_id 확인 후 다시.
  - 마지막 줄: RESULT: OK <편집 URL> / FAIL
"""
import argparse,json,os,subprocess,sys,time
C=os.path.expanduser('~/.claude/skills/chrome-direct/chromectl.py')
ap=argparse.ArgumentParser()
for k in ['match','title','slug','short','desc','tags']: ap.add_argument('--'+k,required=True)
ap.add_argument('--genre',default='Action'); ap.add_argument('--ai',default='graphics,audio,text,code'); a=ap.parse_args()
def cc(*x): return subprocess.run(['python3',C,*x,'--match',a.match],capture_output=True,text=True).stdout.strip()
def mw(code):
    w='try{document.documentElement.dataset.mw=String((function(){'+code+'\n})())}catch(e){document.documentElement.dataset.mw="ERR "+e}'
    return cc('js',"(()=>{delete document.documentElement.dataset.mw;var s=document.createElement('script');s.textContent="+json.dumps(w)+";document.documentElement.appendChild(s);s.remove();return document.documentElement.dataset.mw})()")
desc=open(a.desc).read(); tags=[t.strip() for t in a.tags.split(',') if t.strip()]
print(mw(f'''var $=jQuery,f=function(n){{return $('[name="'+n+'"]')}};
f('game[title]').val({json.dumps(a.title)}).trigger('input').trigger('change');
f('game[slug]').val({json.dumps(a.slug)}).trigger('input').trigger('change');
f('game[short_text]').val({json.dumps(a.short)}).trigger('input').trigger('change');
f('game[type]')[0].selectize.setValue('html');
var ta=f('game[description]');ta.val({json.dumps(desc)});var re=document.querySelector('.redactor-editor,.redactor_editor,.redactor-in');if(re)re.innerHTML={json.dumps(desc)};
var ts=f('game[tags]')[0].selectize;{json.dumps(tags)}.forEach(function(t){{if(ts.options[t])ts.addItem(t,true);else{{ts.setTextboxValue(t);ts.createItem(t,false)}}}});
$('[name="ai_disclosure[ai_generated]"][value=yes]').click();
{json.dumps(['ai_'+x.strip() for x in a.ai.split(',')])}.forEach(function(n){{var e=$('[name="ai_disclosure['+n+']"]')[0];if(e&&!e.checked)e.click()}});
$('[name="game[published]"][value=draft]').click();
return 'type='+f('game[type]').val()+' tags='+f('game[tags]').val();'''))
cc('rclick','--sel','#game_genre_input'); time.sleep(1)
oid=cc('js',f"(()=>{{var g=document.getElementById('game_genre_input');var lb=document.getElementById(g.getAttribute('aria-controls'));var o=lb&&[...lb.querySelectorAll('[role=option]')].find(o=>o.innerText.trim()=={json.dumps(a.genre)});return o?o.id:''}})()")
if oid: cc('press','--sel','#'+oid); time.sleep(1)
print('genre='+cc('js',"document.querySelector('[name=\"game[genre]\"]').value"))
cc('js',"[...document.querySelectorAll('button')].find(x=>/^Save/.test(x.innerText.trim())).click();1"); time.sleep(8)
u=cc('js','location.href'); print(('RESULT: OK ' if 'itch.io/game/edit' in u or '.itch.io/' in u else 'RESULT: FAIL ')+u)
