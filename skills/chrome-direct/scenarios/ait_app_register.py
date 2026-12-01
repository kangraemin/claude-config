#!/usr/bin/env python3
"""[제출] 앱인토스 콘솔 — 새 미니앱 만들기 / 테스트 푸시 / 첫 등록 정보 채우고 검토 요청. 출시는 절대 안 누름.

  ait_app_register.py create <appName> <표시이름> [--game] [--submit]
  ait_app_register.py push   <appName> [--to 서민구] [--submit]                 # 버전 내역 첫 행 '테스트' → '푸시 보내기'
  ait_app_register.py meta   <appName> --deployment <id> --store <store-text.md> --icon <600png> --shots a.png,b.png,c.png[,d.png]
                             --category 생활/콘텐츠/운세 [--dark-icon png] [--submit]
  ait_app_register.py logo   <appName> --icon <600png> [--dark-icon png] [--age-all] [--submit]   # 반려 후 로고 교체·재검토
  ait_app_register.py review <appName> --version 20261022-3 --notes "출시 노트" [--submit]   # 업데이트 버전 검토 요청

- create: 콘솔 화면의 '앱 만들기'는 appName이 이미 쓰이면(다른 워크스페이스 포함) 아무 표시 없이 실패한다.
  그래서 콘솔이 쓰는 API를 탭 안에서 직접 부른다(POST .../workspaces/{ws}/mini-app). 이미 이 워크스페이스에 있으면 EXISTS.
  실패 사유는 그대로 출력(예: miniApp.AppNameAlreadyTaken → 다른 이름으로 다시).
- meta: meta/edit?deploymentId=… 폼을 채운다. store-text.md 의 '## 영어 이름' '## 부제' '## 상세 설명' '## 검색 키워드' '## 출시 노트' 절을 읽는다.
  고객문의 이메일은 같은 워크스페이스의 다른 앱(--cs-from, 기본 oneul-kkum) 값을 복사한다(출력 안 함).
  --submit 이 없으면 채우고 임시저장까지만. --submit 이면 확인 체크 5개(사용자 사전 동의 2026-10-22) → 검토 요청하기.
- 검토 요청은 테스트 푸시를 보내고 테스터가 토스 앱에서 한 번 열어야 풀리던 적이 있다(오늘꿈해몽). 오늘타로는 푸시 직후 바로 됐다.
- 왜 화면 조작인가: 콘솔에 공개 API가 없다. 로그인 쿠키가 있는 탭 안에서 XHR/폼을 쓴다.
  탭은 이미 workspace 탭이 열린 창에 연다(다른 프로필 창은 콘솔 로그아웃 상태).
- MCP initial_review_submit 이 '등록되지 않은 요청입니다'로 막힐 때 이 meta --submit 으로 낸다(11/06 readreply·cheerspick 검토 중 확인).
  성공해도 MSG 에 '검토 중'이 없어 CHECK_SCREEN 으로 끝날 수 있다 → miniapp_meta_status reviewState 로 확인.
게임 앱(11/15 screw-toktok): 1단계에 카테고리 칸이 없고(2단계에 이미 골라져 있음, 첫 combobox=키워드칩) --category 가 CATEGORY_NF 로 멈춘다 → meta 를 건너뛰고
  ait_game_rating.py 로 바로 간다. 상세 설명은 400자 상한이라 초과분은 조용히 저장 안 됨(부제·상세 안 바뀌면 길이부터 본다). 2단계 가로 썸네일(1932x828)은
  accept=.png 파일 칸 중 조상 글에 '1932' 가 든 것에 files_into 후 임시저장. 다른 세션이 탭을 열면 console_tab 이 엉뚱한 탭(인스타)을 집을 수 있다.
검증: 2026-10-22 oneul-tarot-card(오늘타로) 손으로 같은 순서 성공. son-calendar(손없는날 달력)로 스크립트 create·push·meta --submit 전체 성공(검토 중 확인).
  새 앱 첫 meta 는 1단계 글(영어 이름·부제·상세·이메일)이 빈 채 CHECK_SCREEN 으로 끝날 수 있다 → 같은 명령 재실행으로 해결(10/22 ireum-match).
  카테고리 이름이 틀리면 CATEGORY_NF 와 고를 수 있는 목록을 출력(10/22 2단계: 음식·음료|교육|건강|교통|공공·행정|소셜|편의|쇼핑|AI|비즈니스|콘텐츠|여행|일상|정보|재테크, 편의→도구|구독·렌탈|기타).
  meta 재실행: 카테고리 이미 골라져 있으면 건너뜀, 스크린샷은 draft 에 0장일 때만 올림. 영어 이름 15자 초과면 '다음'이 조용히 막혀 사전 검사(TOO_LONG).
  2026-11-06 콘솔 1단계 분류가 바뀌어 '생활'이 없다 → 예 --category '교육·학습/어학' (1단계: 건강|공공·행정|날씨|교육·학습|금융|사진·영상|디자인|소셜|앱테크|엔터테인먼트|도구|교통|자동차|여행|일상·생활|일·비즈니스|커머스·쇼핑|기타, hankuk 검토 요청 성공).
  영어 이름은 단어 첫 글자만 대문자(약어 'BMI'도 거절) → 사전 검사(BAD_CASE).
"""
import argparse, base64, json, os, re, sys, time
sys.path.insert(0, os.path.expanduser('~/.config/claude-accounts/personal/skills/chrome-direct'))
import chromectl as c

API = '/console/api-public/v3/appsintossconsole/workspaces/{ws}'
SETV = r"""function __setv(el,v){const p=el.tagName=='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;
Object.getOwnPropertyDescriptor(p,'value').set.call(el,v);['input','change','blur'].forEach(t=>el.dispatchEvent(new Event(t,{bubbles:true})))}"""


def console_tab(u):
    """이미 콘솔 workspace 탭이 있는 창에 새 탭을 연다(로그인 상태 유지)."""
    before = {r[4] for r in c.tabs(with_id=True)}
    r = c.jxa("var ws=C.windows(); for (var i=0;i<ws.length;i++){var ts=ws[i].tabs(); for(var j=0;j<ts.length;j++){"
              "if(String(ts[j].url()).indexOf('apps-in-toss.toss.im/workspace/')>=0){ ws[i].tabs.push(C.Tab({url:%s})); return 'ok';}}} return 'none';" % c.q(u))
    if r != 'ok':
        sys.exit('RESULT: LOGIN_REQUIRED 콘솔 탭이 열린 창이 없음 — toss_business_login.sh')
    for _ in range(15):
        time.sleep(1)
        new = [x for x in c.tabs(with_id=True) if x[4] not in before]
        if new:
            t = 'id:' + new[-1][4]
            c.jxa("var ws=C.windows(); for (var i=0;i<ws.length;i++){var ts=ws[i].tabs(); for(var j=0;j<ts.length;j++){ if(ts[j].id()==%s){ws[i].activeTabIndex=j+1; return 1}}}" % new[-1][4])
            time.sleep(5)
            return t
    sys.exit('RESULT: ERROR 탭이 안 열림')


def xhr(t, method, path, body=None):
    js = "var x=new XMLHttpRequest();x.open(%s,%s,false);x.setRequestHeader('Content-Type','application/json');x.send(%s);return x.status+' '+x.responseText" % (
        json.dumps(method), json.dumps(path), json.dumps(json.dumps(body)) if body is not None else 'null')
    status, _, text = str(c.js_json(t, js)).partition(' ')
    try:
        return json.loads(text)
    except ValueError:  # 2026-10-22: 생성 POST가 성공했는데 본문이 JSON이 아니어서 죽었다 → 상태·원문을 돌려주고 호출부가 목록으로 확인
        return {'status': status, 'raw': text[:300]}


def click_text(t, text, last=False):
    r = c.js_json(t, "var b=[...document.querySelectorAll('button')].filter(e=>e.textContent.trim()===%s);b=b[%s];if(!b)return 'NOTFOUND';if(b.disabled)return 'DISABLED';b.click();return 'OK'"
                  % (json.dumps(text), 'b.length-1' if last else '0'))
    if r != 'OK':
        raise RuntimeError(f'button {text}: {r}')


def files_into(t, input_js, paths):
    c.run_js(t, 'window.__fs=[]')
    for p in paths:
        b = base64.b64encode(open(p, 'rb').read()).decode()
        c.run_js(t, "window.__b64=''")
        for i in range(0, len(b), 200000):
            c.run_js(t, 'window.__b64+=' + json.dumps(b[i:i + 200000]))
        c.js_json(t, "var s=atob(window.__b64),u=new Uint8Array(s.length);for(var i=0;i<s.length;i++)u[i]=s.charCodeAt(i);"
                     "window.__fs.push(new File([u],%s,{type:'image/png'}));return 1" % json.dumps(os.path.basename(p)), 60)
    r = c.js_json(t, "var inp=%s;if(!inp)return 'NOINPUT';var dt=new DataTransfer();window.__fs.forEach(f=>dt.items.add(f));inp.files=dt.files;"
                     "inp.dispatchEvent(new Event('input',{bubbles:true}));inp.dispatchEvent(new Event('change',{bubbles:true}));return 'OK'" % input_js, 60)
    if r != 'OK':
        raise RuntimeError(f'file input: {r}')
    time.sleep(4 + 2 * len(paths))


def section(md, title):
    m = re.search(r'^## ' + re.escape(title) + r'[^\n]*\n(.*?)(?=^## |\Z)', md, re.S | re.M)
    return m.group(1).strip() if m else ''


def bullet(s):
    return re.sub(r'\s*\(.*?\)\s*$', '', s.lstrip('- ').splitlines()[0]).strip()


def cmd_create(a):
    t = console_tab(f'https://apps-in-toss.toss.im/workspace/{a.ws}/mini-app')
    try:
        apps = xhr(t, 'GET', API.format(ws=a.ws) + '/mini-app')
        names = json.dumps(apps, ensure_ascii=False)
        if f'"appName": "{a.app}"' in names or f'"appName":"{a.app}"' in names:
            print(f'RESULT: EXISTS {a.app}')
            return
        if not a.submit:
            print(f'RESULT: DRY_RUN 만들 수 있음(이 워크스페이스엔 없음) {a.app} {a.title}')
            return
        r = xhr(t, 'POST', API.format(ws=a.ws) + '/mini-app', {'appName': a.app, 'title': a.title, 'appType': 'GAME' if a.game else 'NON_GAME'})
        if r.get('resultType') == 'SUCCESS':
            print(f"RESULT: CREATED {a.app} miniAppId {r['success'].get('miniAppId')}")
        elif 'raw' in r and a.app in json.dumps(xhr(t, 'GET', API.format(ws=a.ws) + '/mini-app'), ensure_ascii=False):
            print(f"RESULT: CREATED {a.app} (응답 {r['status']} 본문이 JSON 아님, 목록에서 확인)")
        else:
            print('RESULT: FAILED', json.dumps(r.get('error', r), ensure_ascii=False)[:300])
    finally:
        c.close_tab(t)


def cmd_push(a):
    t = console_tab(f'https://apps-in-toss.toss.im/workspace/{a.ws}/mini-app/{a.app}/app-build')
    try:
        c.shot(t, '/tmp/ait_push_front.png')  # 뒤에 깔린 탭은 '테스트' 창이 안 그려져 PUSH_NOT_SEEN이 난다(2026-11-10). 앞으로 띄운다
        # 목록이 늦게 그려지거나 눌러도 창이 안 뜰 때가 있다 → 창이 뜰 때까지 다시 누른다(최대 40초)
        HAS = "return [...document.querySelectorAll('[role=dialog]')].some(x=>x.innerText.includes('푸시 보내기'))"
        for _ in range(20):
            try:
                click_text(t, '테스트')
            except RuntimeError:
                time.sleep(2); continue
            time.sleep(2)
            if c.js_json(t, HAS):
                break
        time.sleep(1)
        dlg = c.js_json(t, "var d=[...document.querySelectorAll('[role=dialog]')].filter(x=>x.innerText.includes('푸시 보내기')).pop();return d?d.innerText:''")
        link = re.search(r'intoss-private://\S+', dlg)
        print('LINK', link.group(0) if link else '')
        # 기본 받는 사람은 본인(강래민)뿐이다. 다른 멤버는 칸을 눌러 뜨는 목록(cmdk)에서 고른다
        if a.to:
            c.shot(t, '/tmp/ait_push_front.png')  # 뒤에 깔린 탭은 목록(cmdk)이 안 그려진다. 앞으로 띄운다
        for name in [n.strip() for n in (a.to or '').split(',') if n.strip()]:
            r = 'NOTFOUND'
            for _ in range(8):  # 목록이 늦게 뜨거나 안 열릴 때가 있어 칸을 다시 누른다
                c.js_json(t, "var d=[...document.querySelectorAll('[role=dialog]')].filter(x=>x.innerText.includes('푸시 보내기')).pop();var i=d.querySelector('input[role=combobox]');i.focus();"
                             "['pointerdown','mousedown','pointerup','mouseup','click'].forEach(k=>i.dispatchEvent(new MouseEvent(k,{bubbles:true})));"
                             # 이름을 쳐 넣어 목록을 띄운다(누르기만으론 가끔 안 열린다)
                             "Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(i,%s);i.dispatchEvent(new Event('input',{bubbles:true}));return 1" % json.dumps(name))
                time.sleep(1.5)
                r = c.js_json(t, "var o=[...document.querySelectorAll('[role=option],[role=menuitem],[role=menuitemradio]')].find(o=>o.innerText.trim()==%s);if(!o)return 'NOTFOUND';"
                                 "['pointerdown','mousedown','pointerup','mouseup','click'].forEach(k=>o.dispatchEvent(new MouseEvent(k,{bubbles:true})));return 'ok'" % json.dumps(name))
                if r == 'ok':
                    break
            time.sleep(1)
            if r != 'ok':
                raise RuntimeError(f'멤버 {name}: {r}')
        if a.to:
            print('TO', c.js_json(t, "var d=[...document.querySelectorAll('[role=dialog]')].filter(x=>x.innerText.includes('푸시 보내기')).pop();return [...d.querySelectorAll('[role=combobox]')].map(i=>i.closest('[cmdk-root]').innerText).join('').trim().split(/\s+/).join(',')"))
        if not a.submit:
            print('RESULT: DRY_RUN 푸시 안 보냄')
            return
        c.js_json(t, "var d=[...document.querySelectorAll('[role=dialog]')].filter(x=>x.innerText.includes('푸시 보내기')).pop();[...d.querySelectorAll('button')].find(b=>b.innerText.trim()=='푸시 보내기').click();return 1")
        time.sleep(3)
        sent = c.js_json(t, "return performance.getEntriesByType('resource').some(e=>/bundles\\/test-push/.test(e.name))")
        print('RESULT:', 'PUSHED' if sent else 'PUSH_NOT_SEEN')
    finally:
        c.close_tab(t)


def cmd_meta(a):
    md = open(a.store).read()
    det = section(md, '상세 설명')
    kws = [k.strip() for k in bullet(section(md, '검색 키워드')).split(',') if k.strip()][:10]
    # 콘솔 글자 수 상한(넘으면 '다음'이 조용히 안 넘어간다): 영어 이름 공백 빼고 15, 부제 20
    en, sub = bullet(section(md, '영어 이름')), bullet(section(md, '부제'))
    if len(en.replace(' ', '')) > 15 or len(sub) > 20:
        sys.exit(f'RESULT: TOO_LONG 영어 이름 {len(en.replace(" ", ""))}/15, 부제 {len(sub)}/20')
    # 영어 이름은 단어마다 첫 글자만 대문자('BMI Calculator' 거절 → 'Bmi Calculator', 10/22 bmi-gyesan)
    if any(w[1:] != w[1:].lower() for w in en.split()):
        sys.exit(f'RESULT: BAD_CASE 영어 이름은 단어 첫 글자만 대문자: {en}')
    t = console_tab(f'https://apps-in-toss.toss.im/workspace/{a.ws}/mini-app/{a.app}/meta/edit?deploymentId={a.deployment}')
    try:
        c.js_json(t, "window.onbeforeunload=null;return 1")
        base = API.format(ws=a.ws) + '/mini-app/'
        r = c.js_json(t, SETV + """
          var x=new XMLHttpRequest();x.open('GET',%s,false);x.send();var em=JSON.parse(x.responseText).success.miniApp.csEmail;
          var q=s=>document.querySelector(s);
          __setv(q('[name="step1.titleEn"]'),%s); __setv(q('input[placeholder^="사용자가 얻는 가치"]'),%s);
          __setv(q('textarea'),%s); __setv(q('[name="releaseNote"]'),%s); if(em) __setv(q('[name="step1.csEmail"]'),em);
          return !!em""" % (json.dumps(base + a.cs_from), json.dumps(bullet(section(md, '영어 이름'))), json.dumps(bullet(section(md, '부제'))),
                            json.dumps(det), json.dumps(bullet(section(md, '출시 노트')))))
        print('CS_EMAIL_COPIED', r)
        for _ in range(15):  # 재실행 때 draft 를 다시 그리느라 콤보박스 글자가 늦게 찬다(10/22 '생활 없음'으로 잘못 멈춤)
            if c.js_json(t, "var e=[...document.querySelectorAll('[role=combobox]')][0];return e?e.innerText.trim():''"):
                break
            time.sleep(1)
        cur = lambda i: c.js_json(t, "var e=[...document.querySelectorAll('[role=combobox]')][%d];return e?e.innerText.trim():''" % i)
        # 2026-11-06 sora-godong: 3단계 칸은 고른 뒤 이름 대신 카테고리 ID(예 '663')를 보여 준다 → 숫자면 고른 것으로 본다
        ok = lambda i, label: (lambda v: v == label or (i == 2 and v.isdigit()))(cur(i) or '')
        for i, label in enumerate(a.category.split('/', 2)):  # 3단계 이름에 '/'가 들어간다(뽑기/가챠, 11/06 cheerspick)
            for _ in range(2):  # 이미 골라져 있으면 건너뛴다(재실행). 드롭다운이 늦게 열리면 한 번 더
                if ok(i, label):
                    break
                c.js_json(t, "var e=[...document.querySelectorAll('[role=combobox]')][%d];e.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,pointerType:'mouse'}));e.click();return 1" % i)
                time.sleep(1.5)
                c.js_json(t, "var L=%s;var o=[...document.querySelectorAll('[role=option],[role=menuitem],[role=menuitemradio]')].find(o=>o.innerText.trim()==L)||[...document.querySelectorAll('[data-radix-popper-content-wrapper] *')].filter(e=>e.innerText&&e.innerText.trim()==L).pop();if(!o)return 0;o.dispatchEvent(new PointerEvent('pointerup',{bubbles:true}));o.click();return 1" % json.dumps(label))  # 2026-11 콘솔 카테고리는 radix 메뉴(role=option 아님)
                time.sleep(1)
            if not ok(i, label):
                c.js_json(t, "var e=[...document.querySelectorAll('[role=combobox]')][%d];e.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,pointerType:'mouse'}));e.click();return 1" % i)
                time.sleep(1.5)
                opts = c.js_json(t, "var w=document.querySelector('[data-radix-popper-content-wrapper]');return w?w.innerText.trim().split('\\n').join('|'):''")
                sys.exit(f'RESULT: CATEGORY_NF {label} 없음 — 고를 수 있는 것: {opts}')
        try:
            click_text(t, '임시저장'); time.sleep(3)
        except RuntimeError as e:  # 1단계에 바뀐 게 없으면 버튼이 꺼져 있다(재실행). 그대로 다음으로
            if 'DISABLED' not in str(e):
                raise
        click_text(t, '다음'); time.sleep(3)
        # 로고: 올리면 그 input 이 사라져서 두 번째도 index 0
        for p in [a.icon, a.dark_icon or a.icon]:
            try:
                files_into(t, "[...document.querySelectorAll('input[type=file][accept*=png]')][0]", [p])
            except RuntimeError as e:  # 재실행: 이미 올린 로고는 입력칸이 사라진다(11/06 sora-godong). DRAFT icon/dark 로 확인
                if 'NOINPUT' not in str(e):
                    raise
        if a.replace_shots:  # 스크린샷마다 div.delete-button > button[aria-label=삭제]. 누르면 확인 창 없이 바로 빠진다(10/22 ssum-pandok)
            for _ in range(30):
                if not c.js_json(t, "var b=document.querySelector('.delete-button > button[aria-label=\"삭제\"]');if(!b)return 0;b.click();return 1"):
                    break
                time.sleep(0.8)
        if a.replace_shots or len(xhr(t, 'GET', base + a.app)['success']['draft']['images']) == 0:  # 재실행 때 스크린샷이 중복으로 쌓이지 않게
            c.js_json(t, "var e=[...document.querySelectorAll('*')].filter(e=>e.childElementCount==0&&e.textContent.trim()=='스크린샷 이미지 직접 올리기').pop();(e.closest('button')||e).click();return 1")
            time.sleep(2)
            files_into(t, "[...document.querySelectorAll('input[type=file]')].find(e=>e.multiple)", [os.path.expanduser(p) for p in a.shots.split(',')])
        have = c.js_json(t, "return [...document.querySelectorAll('[data-tds-desktop-multi-select-autocomplete-chip]')].map(e=>e.innerText.trim())")
        for k in kws:
            if k in have:
                continue  # 키워드 칸: 첫 칩이 생기면 placeholder 가 사라져서 label for 로 찾는다
            c.js_json(t, SETV + ";var l=[...document.querySelectorAll('label')].find(l=>l.textContent.trim()=='앱 검색 키워드');var e=document.getElementById(l.htmlFor);"
                      "e.focus();__setv(e,%s);['keydown','keypress','keyup'].forEach(t=>e.dispatchEvent(new KeyboardEvent(t,{key:'Enter',code:'Enter',keyCode:13,which:13,bubbles:true})));return 1" % json.dumps(k))
            time.sleep(0.5)
        if a.submit:
            # 확인 체크만 켠다. '웹보드 게임이에요' 칸까지 켜면 3단계 게임 등급에서 스토어 링크가 막힌다(11/10 spot-difference-daily)
            c.js_json(t, "document.querySelectorAll('input[type=checkbox]').forEach(e=>{let p=e;for(let i=0;i<4;i++)p=p.parentElement;if(!e.checked&&!p.innerText.includes('웹보드'))e.click()});return 1")
        click_text(t, '임시저장'); time.sleep(3)
        d = xhr(t, 'GET', base + a.app)['success']['draft']
        state = {'titleEn': d['titleEn'], 'desc': d['description'], 'detail': len(d['detailDescription'] or ''), 'cs': bool(d['csEmail']),
                 'icon': bool(d['iconUri']), 'dark': bool(d['darkModeIconUri']), 'images': len(d['images']),
                 'keywords': d['impression']['keywordList'], 'category': [p['subCategory']['name'] for p in d['impression']['categoryPaths'] if p.get('subCategory')]
                 or (d['impression'].get('appsInTossCategory') or {}).get('path', [])}  # 2026-11 새 분류는 appsInTossCategory.path
        print('DRAFT', json.dumps(state, ensure_ascii=False))
        if not a.submit:
            print('RESULT: DRY_RUN 임시저장까지')
            return
        try:
            click_text(t, '검토 요청하기', last=True)
        except RuntimeError as e:
            if 'DISABLED' in str(e):  # 토스 앱에서 이 버전을 한 번 열어야 켜진다
                print('RESULT: REVIEW_DISABLED 토스 앱에서 테스트 빌드를 먼저 열어야 함')
                return
            raise
        time.sleep(5)
        msg = c.js_json(t, "return [...document.querySelectorAll('[role=status],[role=alert],[role=dialog]')].map(e=>e.innerText).filter(Boolean).join(' | ')")
        print('MSG', msg)
        print('RESULT:', 'REVIEW_REQUESTED' if '검토 중' in msg else 'CHECK_SCREEN')
    finally:
        c.js_json(t, "window.onbeforeunload=null;return 1")
        c.close_tab(t)


def cmd_logo(a):
    """반려 후 로고 교체: app-build '수정하기' → meta/edit 의 앱 로고·다크 로고 X 로 지우고 새 파일 올림 → (--age-all 이면 사용 연령 전 연령) → 임시저장
    → --submit 이면 '검토 요청하기'. (11/15 screw-toktok '배경 모서리가 둥근 형태' 반려)  출시 버튼은 안 누름."""
    t = console_tab(f'https://apps-in-toss.toss.im/workspace/{a.ws}/mini-app/{a.app}/app-build')
    try:
        for _ in range(10):
            try:
                click_text(t, '수정하기'); break
            except RuntimeError:
                time.sleep(1.5)
        else:
            sys.exit('RESULT: NO_EDIT_BUTTON 반려 상태가 아니거나 수정하기 버튼 없음')
        time.sleep(5)
        c.js_json(t, "window.onbeforeunload=null;return 1")
        print('REJECT', c.js_json(t, "var e=[...document.querySelectorAll('*')].filter(e=>e.childElementCount==0&&e.textContent.trim()=='반려사유').pop();return e?e.parentElement.parentElement.innerText.slice(0,300).replace(/\\n/g,' / '):'none'"))
        field = ("var lab=[...document.querySelectorAll('label')].find(l=>l.textContent.trim()==%s);var p=lab;"
                 "for(var i=0;i<8;i++){p=p.parentElement;if(p.querySelector('input[type=file]')||p.querySelector('[data-tds-desktop-field-readonly] svg'))break;}")
        for label, path in [('앱 로고', a.icon), ('다크모드 앱 로고', a.dark_icon or a.icon)]:
            L = json.dumps(label)
            c.js_json(t, (field % L) + "var s=p.querySelector('[data-tds-desktop-field-box-addon-item=icon]');if(s&&p.querySelector('img'))(s.closest('span')||s).click();return 1")  # 올라간 로고의 X
            time.sleep(2)
            files_into(t, "(function(){" + (field % L) + "return p.querySelector('input[type=file]')})()", [path])
        got = c.js_json(t, "return [...document.querySelectorAll('label')].filter(l=>/로고/.test(l.textContent)).map(l=>{var p=l;for(var i=0;i<8;i++){p=p.parentElement;if(p.querySelector('img'))break}var im=p.querySelector('img');return l.textContent.trim()+'='+(im?im.src.slice(-40):'NOIMG')}).join(' | ')")
        print('LOGOS', got)
        if a.age_all:  # 11/15 screw-toktok: 사용 연령 입력칸이 disabled(만 19세 이상 잠김) → 수정 화면에서 못 바꾼다
            print('AGE', c.js_json(t, "var l=[...document.querySelectorAll('label')].find(l=>l.textContent.trim()=='사용 연령');var i=l&&document.getElementById(l.htmlFor);return i?i.value+(i.disabled?' (잠김, 못 바꿈)':' (바꿀 수 있음)'):'NOAGE'"))
        click_text(t, '임시저장'); time.sleep(3)
        st = xhr(t, 'GET', API.format(ws=a.ws) + '/mini-app/' + a.app)['success']
        d = st.get('draft') or {}
        print('DRAFT', json.dumps({'icon': d.get('iconUri'), 'dark': d.get('darkModeIconUri'), 'minAge': d.get('minAge'), 'maxAge': d.get('maxAge')}))
        if not a.submit:
            print('RESULT: DRY_RUN 임시저장까지'); return
        for _ in range(4):  # '다음'으로 마지막 단계(게임 등급분류)까지 가면 '검토 요청하기'가 나오고, 확인 체크 5개를 켜야 켜진다('웹보드'는 안 켬)
            try:
                click_text(t, '다음'); time.sleep(3)
            except RuntimeError:
                break
        c.js_json(t, "document.querySelectorAll('input[type=checkbox]').forEach(e=>{let p=e;for(let i=0;i<4;i++)p=p.parentElement;if(!e.checked&&!p.innerText.includes('웹보드'))e.click()});return 1")
        time.sleep(1)
        try:
            click_text(t, '검토 요청하기', last=True)
        except RuntimeError as e:
            print('RESULT: REVIEW_DISABLED', e); return
        time.sleep(5)
        msg = c.js_json(t, "return [...document.querySelectorAll('[role=status],[role=alert],[role=dialog]')].map(e=>e.innerText).filter(Boolean).join(' | ')")
        print('MSG', msg)
        st = xhr(t, 'GET', API.format(ws=a.ws) + '/mini-app/' + a.app)['success']
        print('STATE approvalType', st.get('approvalType'), 'hasInReview', st.get('hasInReview'))
        print('RESULT:', 'REVIEW_REQUESTED' if '검토 중' in msg or st.get('approvalType') != 'REJECTED' else 'CHECK_SCREEN')
    finally:
        c.js_json(t, "window.onbeforeunload=null;return 1")
        c.close_tab(t)


def cmd_review(a):
    """업데이트 버전: 버전 내역의 그 행 '검토 요청하기' → 창에 출시 노트(--notes) → 요청. 상태 '검토 중' 확인."""
    t = console_tab(f'https://apps-in-toss.toss.im/workspace/{a.ws}/mini-app/{a.app}/app-build')
    row = "var tr=[...document.querySelectorAll('table tbody tr')].find(r=>r.children[1]&&r.children[1].innerText.trim()==%s);" % json.dumps(a.version)
    dlg = "var d=[...document.querySelectorAll('[role=dialog],[role=alertdialog]')].pop();"
    status = lambda: c.js_json(t, row + "return tr?tr.children[3].innerText.trim():null")
    try:
        for _ in range(15):
            if status():
                break
            time.sleep(1)
        st = status()
        print('STATUS', st)
        if st is None:
            sys.exit(f'RESULT: NO_VERSION {a.version}')
        if st == '검토 중':
            print('RESULT: REVIEW_REQUESTED 이미 검토 중'); return
        b = c.js_json(t, row + "var b=[...tr.querySelectorAll('button')].find(b=>b.innerText.trim()=='검토 요청하기');return b?(b.disabled?'DISABLED':'OK'):'NONE'")
        if b != 'OK':
            sys.exit(f'RESULT: {b} 검토 요청하기 버튼 (DISABLED = 토스 앱에서 그 버전을 한 번 열어야 켜짐)')
        c.js_json(t, row + "[...tr.querySelectorAll('button')].find(b=>b.innerText.trim()=='검토 요청하기').click();return 1")
        time.sleep(2)
        text = c.js_json(t, dlg + "return d?d.innerText:''")
        print('DIALOG', text[:300].replace('\n', ' / '))
        if not a.submit:
            c.js_json(t, dlg + "var x=[...d.querySelectorAll('button')].find(b=>/취소|닫기/.test(b.innerText));if(x)x.click();return 1")
            print('RESULT: DRY_RUN 창만 열어 봄'); return
        if c.js_json(t, dlg + "return !!d.querySelector('textarea')"):
            if not a.notes:
                sys.exit('RESULT: NEED_NOTES --notes 필요')
            c.js_json(t, SETV + dlg + "__setv(d.querySelector('textarea'),%s);return 1" % json.dumps(a.notes))
        r = c.js_json(t, dlg + "var bs=[...d.querySelectorAll('button')].filter(b=>!b.disabled&&!/취소|닫기|출시하기/.test(b.innerText));"
                      "var b=bs.find(b=>/검토 요청|요청하기|요청|확인/.test(b.innerText));if(!b)return 'NOBUTTON:'+bs.map(b=>b.innerText).join('|');b.click();return 'OK'")
        print('PRESS', r)
        for _ in range(20):
            time.sleep(1.5)
            if status() == '검토 중':
                print('RESULT: REVIEW_REQUESTED'); return
        print('RESULT: UNCONFIRMED', status(), '— 다시 누르지 말고 ait_builds.py 로 확인')
    finally:
        c.close_tab(t)


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('cmd', choices=['create', 'push', 'meta', 'review', 'logo'])
ap.add_argument('app')
ap.add_argument('title', nargs='?')
ap.add_argument('--ws', default='35273')
ap.add_argument('--game', action='store_true')
ap.add_argument('--submit', action='store_true')
ap.add_argument('--deployment')
ap.add_argument('--store')
ap.add_argument('--icon')
ap.add_argument('--dark-icon')
ap.add_argument('--shots')
ap.add_argument('--replace-shots', action='store_true', help='올라가 있는 스크린샷을 지우고 --shots 로 바꾼다')
ap.add_argument('--category', default='생활/콘텐츠/운세')
ap.add_argument('--cs-from', default='oneul-kkum')
ap.add_argument('--version')
ap.add_argument('--notes')
ap.add_argument('--age-all', action='store_true', help='logo: 사용 연령을 전 연령으로')
ap.add_argument('--to', help='push: 본인 말고 더 보낼 멤버 이름, 쉼표로(예: 서민구)')
a = ap.parse_args()
if a.app.isdigit():  # 11/06: miniAppId(90726)를 넣으면 draft API 가 None → appName 을 넣는다
    sys.exit('RESULT: BAD_APP appName(예 readreply)을 넣어야 함, miniAppId 아님')
# 백그라운드 셸이 Chrome Apple Events 권한(-1743)이 없으면 Ghostty에서 같은 명령을 다시 돌린다
from _common import relay_if_denied
relay_if_denied()
{'create': cmd_create, 'push': cmd_push, 'meta': cmd_meta, 'review': cmd_review, 'logo': cmd_logo}[a.cmd](a)
