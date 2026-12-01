# CLAUDE_P_MAX=0 (모델 호출 없음) — commonz042 신청 글 첨부를 로그인 상태로 받아 sent/ 파일과 SHA256 대조(읽기 전용)
import os,re,sys,requests,hashlib,html,datetime
env={}
for l in open(os.path.expanduser('~/.claude/.env')):
    if '=' in l and not l.startswith('#'): k,v=l.strip().split('=',1); env[k]=v.strip('"\'')
wr=sys.argv[1]; out=sys.argv[2]; sent=sys.argv[3]
B='https://www.commonz042.kr/bbs'; s=requests.Session(); s.headers['User-Agent']='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36'
s.get(B+'/login.php'); sfx='_KIM' if os.environ.get('WHO')=='kim' else ''  # 김은미: WHO=kim
s.post(B+'/login_check.php',data={'mb_id':env['DJSI_ID'+sfx],'mb_password':env['DJSI_PW'+sfx],'url':'/'})
V=f'{B}/board.php?bo_table=client_apply&wr_id={wr}'
t=s.get(V).text; open(out+'/view.html','w').write(t)
print('checked_at',datetime.datetime.now().isoformat(timespec='seconds'))
print('logged_in','logout.php' in t)
txt=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t))
for m in re.finditer(r'([^ ]+\.(?:pdf|png|jpg|zip)) \(([0-9.]+[KMG]?)\)',txt): print('listed',m.group(1),m.group(2))
for m in re.finditer(r'(\d{2,4}-\d{2}-\d{2} \d{2}:\d{2}(?::\d{2})?)',txt): print('time',m.group(1)); 
links=sorted(set(html.unescape(x) for x in re.findall(r'href="([^"]*download\.php[^"]*)"',t)))
local={}
for f in os.listdir(sent):
    if f.endswith(('.pdf','.zip','.jpg','.png')): b=open(os.path.join(sent,f),'rb').read(); local[hashlib.sha256(b).hexdigest()]=(f,len(b))
for i,u in enumerate(links):
    r=s.get(u,headers={'Referer':V}); h=hashlib.sha256(r.content).hexdigest()
    open(f'{out}/dl{i}.bin','wb').write(r.content)
    print('dl',i,r.status_code,len(r.content),h,'MATCH '+local[h][0] if h in local else 'NO MATCH', r.headers.get('content-disposition','')[:120])
for h,(f,n) in local.items(): print('local',f,n,h)
