"""일본 커뮤니티 가입(LLM 없음, 2026-12-04 실제 가입에 쓴 순서).
  python3 jp_community_signup.py nico|misskey --persona STAMP --profile "Profile 9" --name オグリスタンプ --email E [--id oguristamp] [--submit]
- nico: 이메일 → 6자리 코드(네이버 메일 Profile 5에서 읽음) → 프로필. 지메일 별칭(+)은 '올바르지 않은 주소'라 네이버 메일을 쓴다.
- misskey: 동의 3개 → 양식 → Turnstile이 저절로 통과될 때만 제출 → 메일의 signup-complete 링크.
- 사람 확인(reCAPTCHA·hCaptcha 체크)은 누르지 않고 BLOCKED. 12/04 hatena·pixiv·Bluesky가 여기서 막힘, mixi2는 앱에서만 가입.
- --submit 없으면 첫 양식을 채우기 직전까지. tmux -L gh 안에서 돌린다.
"""
import argparse, json, os, re, secrets, string, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import chromectl as c
ap = argparse.ArgumentParser()
ap.add_argument('site', choices=['nico', 'misskey'])
for k in ('persona', 'profile', 'name', 'email'): ap.add_argument('--' + k, required=True)
ap.add_argument('--id', default=''); ap.add_argument('--submit', action='store_true')
a = ap.parse_args()
ENV = os.path.expanduser('~/.claude/sns.env')
def put(k, v):
    L = [l for l in open(ENV).read().splitlines() if not l.startswith(k + '=')] + [f'{k}="{v}"']
    open(ENV, 'w').write('\n'.join(L) + '\n'); os.chmod(ENV, 0o600)
PW = 'Aa7' + ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(15))
P = f'{a.persona}_{a.site.upper()}_'
SET = "const V=(e,v)=>{e.focus();Object.getOwnPropertyDescriptor(e.tagName=='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype,'value').set.call(e,v);for(const t of['input','change','blur'])e.dispatchEvent(new Event(t,{bubbles:true}))};const S=(q,v)=>{const e=document.querySelector(q);if(!e)return 0;V(e,v);return 1};"
def clk(t, pat): return c.js_json(t, "const b=[...document.querySelectorAll('button')].filter(e=>e.offsetParent&&!e.disabled&&new RegExp(%s).test(e.innerText.trim()));if(b.length)b[b.length-1].click();return b.length" % json.dumps(pat))
def end(m, rc=0): print('RESULT:', m); sys.exit(rc)
def nico():
    t = c.new_tab('https://account.nicovideo.jp/register/email', profile=a.profile); time.sleep(9)
    if not c.js_json(t, "return document.querySelectorAll('input[name=identifier]').length"): end('BLOCKED 이메일 칸 없음', 1)
    if not a.submit: c.close_tab(t); end('OK dry-run')
    c.js_json(t, SET + "return S('input[name=identifier]',%s)" % json.dumps(a.email)); time.sleep(2); clk(t, '^次へ'); time.sleep(15)
    m_ = c.new_tab('https://mail.naver.com/v2/folders/0/all', profile='Profile 5'); time.sleep(9)
    c.js_json(m_, "const x=[...document.querySelectorAll('li.mail_item')].find(e=>/認証コード/.test(e.innerText));(x.querySelector('a.mail_title_link')||x.querySelector('a[href*=read]')||x).click();return 1"); time.sleep(8)
    tx = c.js_json(m_, 'return document.body.innerText'); c.close_tab(m_)
    code = re.search(r'(?<!\d)(\d{6})(?!\d)', tx[max(0, tx.find('認証コード')):])
    if not code: end('BLOCKED 코드 메일 없음', 1)
    c.js_json(t, SET + "[...%s].forEach((d,i)=>S('#code-input-'+i,d)||S('input[name=code-input-'+i+']',d));return 1" % json.dumps(code.group(1))); time.sleep(3); clk(t, '^次へ'); time.sleep(8)
    y, mo, d = re.search(r'생년월일[^0-9]{0,20}(\d{4})\D{0,3}(\d{1,2})\D{0,3}(\d{1,2})', open(os.path.expanduser('~/Documents/oguri-works/개인정보.md')).read()).groups()
    put(P + 'PW', PW)
    c.js_json(t, SET + "const q=(n,x)=>{const s=document.querySelector('select[name='+n+']');V(s,[...s.options].find(o=>o.text.trim()==x).value)};S('input[name=password]',%s);S('input[name=passwordConfirm]',%s);S('input[name=nickname]',%s);q('birthYear',%s);q('birthMonth',%s);q('birthDay',%s);q('gender','回答しない');const r=document.querySelector('input[name=receiveEmail]');if(r.checked)r.click();document.querySelector('input[name=termsAgreement]').click();return 1" % tuple(json.dumps(x) for x in (PW, PW, a.name, y, str(int(mo)), str(int(d))))); time.sleep(3)
    clk(t, '^登録する'); time.sleep(10); c.goto(t, 'https://account.nicovideo.jp/my/account'); time.sleep(8)
    if a.name not in c.js_json(t, 'return document.body.innerText'): end('BLOCKED 가입 확인 안 됨', 1)
    put(P + 'ID', a.email); put(P + 'PROFILE', a.profile); c.close_tab(t); end('JOINED nico')
def misskey():
    t = c.new_tab('https://misskey.io/', profile=a.profile); time.sleep(8); c.front(t)
    clk(t, '이 서버에 가입|Join this server|このサーバーに登録'); time.sleep(5)
    n = c.js_json(t, "return document.querySelectorAll('input[type=checkbox]').length")
    if not n: end('BLOCKED 동의 화면 없음(이미 로그인됐거나 화면 변경)', 1)
    if not a.submit: c.close_tab(t); end('OK dry-run')
    for _ in range(3):
        c.js_json(t, "const v=[...document.querySelectorAll('input[type=checkbox]')].filter(e=>!e.checked);if(v[0])v[0].click();return 1"); time.sleep(3); clk(t, '^(확인|OK)$'); time.sleep(3)
    clk(t, '^(계속|Continue|続ける)'); time.sleep(6); put(P + 'PW', PW)
    c.js_json(t, SET + "S('input[autocomplete=username]',%s);S('input[type=email]',%s);document.querySelectorAll('input[type=password]').forEach(e=>V(e,%s));return 1" % tuple(json.dumps(x) for x in (a.id, a.email, PW)))
    for _ in range(8):
        time.sleep(5)
        if clk(t, '^(시작하기|Get Started|始める)'): break
    else: end('BLOCKED 사람 확인이 저절로 통과되지 않음', 1)
    time.sleep(25)
    r = subprocess.run([sys.executable, HERE + '/gmail_code.py', 'misskey to:' + a.email, '--link', 'signup-complete', '--newer', '10m'], capture_output=True, text=True, timeout=150).stdout
    m = re.search(r'https://misskey\.io/\S*signup-complete/[\w-]+', r)
    if not m: end('BLOCKED 확인 메일 없음', 1)
    c.goto(t, m.group(0)); time.sleep(7); clk(t, '^(알겠어요|Got it)'); time.sleep(9)
    if '@' + a.id not in c.js_json(t, 'return document.body.innerText'): end('BLOCKED 가입 확인 안 됨', 1)
    put(P + 'ID', a.id); put(P + 'PROFILE', a.profile); c.close_tab(t); end('JOINED misskey')
globals()[a.site]()
