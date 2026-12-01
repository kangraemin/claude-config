"""DAKER(daker.ai, 데이콘) 해커톤 제출: (DACON 가입) → 참가 신청 → 제목·링크·ZIP·PDF 업로드(자동 임시저장) → 서버 파일 해시 대조 → 최종 제출.
11/16 제주 AI Agent 김은미 안(Profile 16)을 손으로 성공한 순서를 옮김(통째 실행은 미검증).
사용:
  python3 daker_submit.py --slug jeju-ai-bigdata-agent-challenge --profile "Profile 16" --email eunmikim19950109@gmail.com \
      --nick 김은미 --title "제목" --zip a.zip --pdf b.pdf [--demo URL] [--github URL] [--submit] [--shot-dir d]
  --status 만 주면 내 제출 상태·해시만 본다.
요점(삽질 기록):
- 로그인 = DAKER '로그인' → DACON 구글 OAuth(계정 고르기 → '계속'). 처음이면 dacon.io/signup으로 간다.
- signup: 닉네임은 JS 값 넣기로 Vue 모델에 안 들어감 → 실제 클릭 후 클립보드 붙여넣기(cmd+v). 옆 '확인'(중복체크)은 실제 클릭.
  버튼 id를 바꾸면 페이지가 'Cannot set properties of null (setting disabled)' 500으로 깨진다(속성은 data-*만).
  필수 체크 3개(14세·약관·개인정보) 실제 클릭 → reCAPTCHA 체크박스(iframe 왼쪽 28,39) 실제 클릭 → '가입'.
  그 뒤 메일 'dacon.io/api/verify_mail?...' 링크를 열어야 로그인된다(메일은 IMAP으로 읽음, --imap-pw-env).
- 참가 신청: 동의 체크박스(button[role=checkbox])는 press로 → '참가 신청 완료하기' 실제 클릭.
- 제출 칸: '결과물 제출' → 제목(placeholder '프로젝트 제목을 입력하세요')·데모(https://...)·input[accept=.zip]·input[accept*=pdf]. 자동 저장.
- 서버 기록: GET /api/hackathons/<hid>/participations/my → id → /participations/<id>/submissions (pdfUrl·zipUrl·status·isFinal).
- 최종 제출 = [data-testid=button-submit-final] 실제 클릭 → 대화상자 '제출 완료'. 되돌릴 수 없음.
"""
import argparse, hashlib, imaplib, email, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct')); import chromectl as c


def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def env(k):
    for l in open(os.path.expanduser('~/.claude/.env')):
        m = re.match(r'([A-Z0-9_]+)=(.*)', l.strip())
        if m and m.group(1) == k: return m.group(2).strip().strip('"\'')


def google_login(t, mail):
    c.js_json(t, "const b=[...document.querySelectorAll('a,button')].filter(e=>e.innerText.trim()=='로그인')[0]; if(b) b.click(); return 1"); time.sleep(6)
    if 'accounts.google' in c.js_json(t, "return location.href"):
        c.rclick(t, sel=f'[data-identifier="{mail}"]'); time.sleep(7)
        if 'accounts.google' in c.js_json(t, "return location.href"): c.rclick(t, text='계속'); time.sleep(8)


def signup(t, a):
    c.rclick(t, sel='input[placeholder^="닉네임"]'); time.sleep(0.5)
    subprocess.run(['pbcopy'], input=a.nick, text=True); subprocess.run(['cliclick', 'kd:cmd', 't:v', 'ku:cmd']); time.sleep(1)
    c.js_json(t, "let p=document.querySelector('input[placeholder^=\"닉네임\"]'); for(let i=0;i<6;i++)p=p.parentElement; p.querySelector('button').setAttribute('data-x','nickchk'); return 1")
    c.rclick(t, sel='[data-x=nickchk]'); time.sleep(3)
    c.js_json(t, "const b=document.querySelector('.swal2-confirm'); if(b) b.click(); return 1"); time.sleep(1)
    ids = c.js_json(t, "return [...document.querySelectorAll('input[type=checkbox]')].map(e=>e.id)")
    for i in ids[:3]:
        if not c.js_json(t, f"return document.getElementById('{i}').checked"): c.rclick(t, sel='#' + i); time.sleep(0.7)
    r = c.js_json(t, "const f=document.querySelector('iframe[title=reCAPTCHA]'); f.scrollIntoView({block:'center',behavior:'instant'}); const b=f.getBoundingClientRect(); const top=window.outerHeight-window.innerHeight; return Math.round(window.screenX+b.left+28)+','+Math.round(window.screenY+top+b.top+39)")
    c.front(t); time.sleep(0.5); subprocess.run(['cliclick', 'c:' + r]); time.sleep(5)
    c.js_json(t, "[...document.querySelectorAll('button')].filter(e=>e.innerText.trim()=='가입')[0].setAttribute('data-x','join'); return 1")
    c.rclick(t, sel='[data-x=join]'); time.sleep(20)
    M = imaplib.IMAP4_SSL('imap.gmail.com'); M.login(a.email, env(a.imap_pw_env)); M.select('INBOX', readonly=True)
    for i in reversed(M.search(None, '(FROM "dacon")')[1][0].split()):
        msg = email.message_from_bytes(M.fetch(i, '(RFC822)')[1][0][1]); body = ''
        for p in msg.walk():
            if p.get_content_type() in ('text/html', 'text/plain'): body += p.get_payload(decode=True).decode('utf8', 'ignore')
        u = re.findall(r'https://dacon\.io/api/verify_mail\?[^"\'\s<>]+', body)
        if u: c.goto(t, u[0].replace('&amp;', '&')); time.sleep(5); return True
    return False


def my_sub(t, hid):
    c.js_json(t, "window.__s=null; fetch('/api/hackathons/%s/participations/my').then(r=>r.json()).then(j=>fetch('/api/hackathons/%s/participations/'+j.participations[0].id+'/submissions')).then(r=>r.text()).then(s=>window.__s=s).catch(e=>window.__s='[]'); return 1" % (hid, hid))
    time.sleep(4); j = json.loads(c.js_json(t, "return window.__s") or '[]')
    L = j if isinstance(j, list) else (j.get('submissions') or j.get('data') or [])
    return L[0] if L else None


def server_hash(t, urls):
    c.js_json(t, "window.__h={}; const hx=b=>[...new Uint8Array(b)].map(v=>v.toString(16).padStart(2,'0')).join(''); %s.forEach(u=>fetch(u).then(r=>r.arrayBuffer()).then(b=>crypto.subtle.digest('SHA-256',b).then(d=>window.__h[u]=hx(d)))); return 1" % json.dumps(urls))
    for _ in range(20):
        time.sleep(3); h = json.loads(c.js_json(t, "return JSON.stringify(window.__h)"))
        if all(u in h for u in urls): return h
    return h


def main():
    ap = argparse.ArgumentParser()
    for k in ('slug', 'profile', 'email', 'nick', 'title', 'zip', 'pdf', 'demo', 'github', 'shot_dir'): ap.add_argument('--' + k.replace('_', '-'))
    ap.add_argument('--imap-pw-env', default='KIMEUNMI_GMAIL_APP_PASSWORD'); ap.add_argument('--submit', action='store_true'); ap.add_argument('--status', action='store_true')
    a = ap.parse_args()
    t = c.new_tab(f'https://daker.ai/public/hackathons/{a.slug}', profile=a.profile); time.sleep(6)
    if '로그아웃' not in c.page_text(t)[:400]:
        google_login(t, a.email)
        if 'dacon.io/signup' in c.js_json(t, "return location.href"):
            if not signup(t, a): print('RESULT: BLOCKED 가입 인증 메일 못 찾음'); return 2
            c.goto(t, f'https://daker.ai/public/hackathons/{a.slug}'); time.sleep(5); google_login(t, a.email)
    hid = c.js_json(t, "return fetch('/api/hackathons/%s').then(r=>r.json()).then(j=>window.__hid=(j.data||j).id),1" % a.slug); time.sleep(2)
    hid = c.js_json(t, "return window.__hid")
    s = my_sub(t, hid)
    if s and s.get('isFinal'):
        print(json.dumps({k: s.get(k) for k in ('id', 'status', 'title', 'submittedAt', 'pdfOriginalFilename', 'zipOriginalFilename')}, ensure_ascii=False))
        print('RESULT: ALREADY_SUBMITTED'); return 0
    if a.status: print(json.dumps(s, ensure_ascii=False)[:800] if s else 'no submission'); return 0
    if '참가 신청됨' not in c.page_text(t):
        c.press(t, sel='button[role=checkbox]'); time.sleep(1); c.rclick(t, text='참가 신청 완료하기'); time.sleep(5)
    c.click(t, text='결과물 제출'); time.sleep(5)
    c.fill(t, 'input[placeholder="프로젝트 제목을 입력하세요"]', a.title)
    if a.demo: c.fill(t, 'input[placeholder="https://..."]', a.demo)
    if a.github: c.fill(t, 'input[placeholder="https://github.com/..."]', a.github)
    print(c.upload_file(t, a.zip, selector='input[type=file][accept=".zip"]', mime='application/zip')); time.sleep(12)
    print(c.upload_file(t, a.pdf, selector='input[type=file][accept*=pdf]', mime='application/pdf')); time.sleep(10)
    s = my_sub(t, hid)
    h = server_hash(t, [s['pdfUrl'], s['zipUrl']])
    ok = h.get(s['pdfUrl']) == sha(a.pdf) and h.get(s['zipUrl']) == sha(a.zip)
    print(json.dumps({'title': s.get('title'), 'status': s.get('status'), 'hash_match': ok}, ensure_ascii=False))
    if not ok: print('RESULT: FAILED 서버 파일 해시 불일치(제출 안 함)'); return 1
    if not a.submit: print('RESULT: DRYRUN 임시저장까지(최종 제출 안 누름)'); return 0
    c.rclick(t, sel='[data-testid=button-submit-final]'); time.sleep(3)
    c.js_json(t, "const d=document.querySelector('[role=alertdialog],[role=dialog]'); [...d.querySelectorAll('button')].filter(b=>b.innerText.trim()=='제출 완료')[0].click(); return 1"); time.sleep(8)
    s = my_sub(t, hid)
    if a.shot_dir:
        os.makedirs(a.shot_dir, exist_ok=True); c.shot(t, os.path.join(a.shot_dir, 'proof-1.png'))
    print(json.dumps({k: s.get(k) for k in ('id', 'status', 'isFinal', 'submittedAt')}, ensure_ascii=False))
    print('RESULT: ' + ('SUBMITTED' if s.get('isFinal') else 'UNCONFIRMED — 다시 누르지 말고 --status로 확인')); return 0 if s.get('isFinal') else 2


if __name__ == '__main__':
    sys.exit(main())
