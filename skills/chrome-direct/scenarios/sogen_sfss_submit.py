#!/usr/bin/env python3
"""創元SF短編賞 웹 응모 폼(pro.form-mailer.jp/fms/8eb6347778249) 입력·제출.
python3 sogen_sfss_submit.py --txt <作品名_応募.txt> --title 作品名 --pen カン,レミン --pen-kana かん,れみん \
   [--info-md ~/Documents/oguri-works/개인정보.md] [--profile 'Profile 1'] [--job 会社員] [--gender 0|1|2] [--submit --contest-id id]
- 해외(한국) 주소: 우편번호 000-0000·都道府県 その他, 시·번지는 영문, 실제 주소(영문·한글·우편번호)와 +82 전화는 連絡先補足 칸.
  우편번호는 카카오 로컬 API(AREA_KAKAO_REST_KEY)로 도로명 주소에서 찾음.
- 라디오 값: 성별 0=男性 1=女性 2=その他, AI 0=使用している 1=していない (Chrome 자동 번역이 라벨을 바꾸므로 값으로 고름)
- 확인 화면(/submissions/confirm)까지 가서 오류 없으면 dry-run 종료. --submit이면 잠금(mkdir lock) 뒤 업로드 파일 SHA256 확인 → 送信 1회 → thanks?submission_id 확인.
- 送信 뒤 확인 못 하면 다시 누르지 말 것. 접수 완료 메일(sf@tsogen.co.jp '応募受付完了', 受付番号)은 gmail_search로 확인.
- 김은미: --profile 'Profile 16' --info-md ~/Documents/oguri-works/개인정보-김은미.md (메일 칸은 그 파일의 이메일)
  + 반드시 --gender 1 --job 無職 (기본값은 男性·会社員). 김은미 거주지 줄은 형식이 달라 주소 파싱을 dry-run으로 먼저 확인
  11/25 김은미 접수(54014506, 受付番号0220)는 같은 흐름의 일회용 스크립트로, 주소는 손으로 로마자·우편번호 5자리 생략.
Verified: 2026-11-25 강래민 같은 순서 단계별 실행 SUBMITTED(submission_id 54014475, 受付番号0219). 이 파일 통째 실행은 미검증."""
import sys, json, re, os, time, datetime, hashlib, argparse, urllib.request, urllib.parse, subprocess
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct'))
import chromectl as c
URL = 'https://pro.form-mailer.jp/fms/8eb6347778249'
ROOT = '/Users/ram/programming/vibecoding/공모전'
ap = argparse.ArgumentParser()
ap.add_argument('--txt', required=True); ap.add_argument('--title', required=True)
ap.add_argument('--pen', required=True); ap.add_argument('--pen-kana', required=True)
ap.add_argument('--info-md', default=os.path.expanduser('~/Documents/oguri-works/개인정보.md'))
ap.add_argument('--profile', default='Profile 1'); ap.add_argument('--job', default='会社員（ソフトウェア開発者）')
ap.add_argument('--gender', default='0'); ap.add_argument('--submit', action='store_true'); ap.add_argument('--contest-id')
a = ap.parse_args()

def env(k):
    for p in [os.path.join(ROOT, '.env'), os.path.expanduser('~/.claude/.env')]:
        if os.path.exists(p):
            for l in open(p):
                if l.startswith(k + '='): return l.split('=', 1)[1].strip().strip('"\'')
    return ''

def info():
    t = open(a.info_md).read()
    birth = re.search(r'- 생년월일:\s*(\d{4})-(\d{2})-(\d{2})', t).groups()
    phone = re.search(r'- 휴대폰:\s*(\d{3})-(\d{4})-(\d{4})', t).groups()
    email = re.search(r'- 이메일:\s*(\S+@\S+)', t).group(1)
    addr = re.search(r'- 거주지:\s*([^(\n]+)', t).group(1).strip().rstrip(',')
    name = re.search(r'- 이름:\s*(\S+)', t).group(1)
    road = addr.split(',')[0].strip()
    req = urllib.request.Request('https://dapi.kakao.com/v2/local/search/address.json?query=' + urllib.parse.quote(road),
                                 headers={'Authorization': 'KakaoAK ' + env('AREA_KAKAO_REST_KEY')})
    ra = json.load(urllib.request.urlopen(req))['documents'][0]['road_address']
    unit = addr.split(',', 1)[1].strip() if ',' in addr else ''
    um = re.match(r'(\d+)동\s*(\d+)호', unit)
    rm = re.match(r'(.+?)(\d+)길$', ra['road_name']) or re.match(r'(.+)$', ra['road_name'])
    # 도로명 로마자는 자동 변환이 어려워 한글 그대로 + 영문 구·시만. 필요하면 --block로 덮어쓰기(TODO)
    bno = ra['main_building_no'] + ('-' + ra['sub_building_no'] if ra['sub_building_no'] else '')
    b = datetime.date(*map(int, birth)); d = datetime.date.today()
    age = d.year - b.year - ((d.month, d.day) < (b.month, b.day))
    bld = f"Bldg {um.group(1)}, Unit {um.group(2)}" if um else unit
    block = f"{bno}, {ra['road_name']}"
    note = ("海外（韓国）在住のため、住所・電話番号を以下のとおり補足します。\n"
            f"住所（韓国語表記）: (우){ra['zone_no']} {addr}\n"
            f"住所: {bld}, {block}, {ra['region_2depth_name']}, Seoul {ra['zone_no']}, Republic of Korea\n"
            "郵便番号欄は日本の形式に合わないため「000-0000」と入力しました。\n"
            f"電話番号（国際表記）: +82-{phone[0][1:]}-{phone[1]}-{phone[2]}\n"
            f"本名のハングル表記: {name}")
    return dict(age=str(age), phone=phone, email=email, city='Seoul, Republic of Korea', block=block, bld=bld, note=note)
FILL = r'''
const V = %s;
function setv(el,v){const p=Object.getPrototypeOf(el);const d=Object.getOwnPropertyDescriptor(p,'value');d.set.call(el,v);el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));el.dispatchEvent(new Event('blur',{bubbles:true}));}
const q=n=>document.querySelector('[name="'+n+'"]:not([type=hidden])');
const set={field_1285257:'母はまだ沈んでいる途中',field_1285256_sei:'カン',field_1285256_mei:'レミン',field_1285253_sei:'かん',field_1285253_mei:'れみん',field_1285262_sei:'カン',field_1285262_mei:'レミン',field_1285252_sei:'かん',field_1285252_mei:'れみん',field_1285264:V.age,field_1285255:'会社員（ソフトウェア開発者）',field_1285258_1:V.phone[0],field_1285258_2:V.phone[1],field_1285258_3:V.phone[2],field_1285261:V.email,field_1285259_zip1:'000',field_1285259_zip2:'0000',field_1285259_city:V.city,field_1285259_block:V.block,field_1285259_building:V.bld,field_1285249:V.note,field_1542653:''};
for(const [k,v] of Object.entries(set)){const e=q(k); if(!e) return {err:'missing '+k}; setv(e,v);}
const pref=q('field_1285259_pref'); const opt=[...pref.options].find(o=>o.value==='その他'||o.textContent.trim()==='その他'); if(!opt) return {err:'no sonota', opts:[...pref.options].slice(-3).map(o=>o.value)}; setv(pref,opt.value);
const radio=(n,val)=>{const r=[...document.querySelectorAll('input[type=radio][name="'+n+'"]')].find(x=>x.value===val); if(!r) return false; r.click(); return r.checked;};
const g=radio('field_1285260','0'); const ai=radio('field_4797477','0');
const cb=document.querySelector('input[type=checkbox][name=field_4430259]'); if(!cb.checked) cb.click();
return {g, ai, cb:cb.checked, radios:[...document.querySelectorAll('input[type=radio]')].map(r=>r.name+'='+r.value)};
'''
CHECK = r'''
const out={};
document.querySelectorAll('input,select,textarea').forEach(e=>{ if(e.type==='hidden'&&!/file/.test(e.name)) return; if(e.type==='radio'||e.type==='checkbox'){ if(e.checked) out[e.name]=e.value||'on'; return;} out[e.name]= e.type==='file'? (e.files.length? e.files[0].name+':'+e.files[0].size:'') : (e.value? (/_file_/.test(e.name)? e.value.slice(0,40): 'len'+e.value.length):'');});
const inv=[...document.querySelectorAll('input,select,textarea')].filter(e=>e.willValidate && !e.checkValidity()).map(e=>e.name);
const errs=[...document.querySelectorAll('.invalid-feedback,.error,.text-danger,.alert')].filter(e=>e.offsetParent&&e.innerText.trim()).map(e=>e.innerText.trim().slice(0,80));
return {out, inv, errs, url:location.href};
'''

V = info()
pen = a.pen.split(','); kana = a.pen_kana.split(',')
FILL2 = FILL.replace("'母はまだ沈んでいる途中'", json.dumps(a.title, ensure_ascii=False)).replace("'カン'", json.dumps(pen[0], ensure_ascii=False)).replace("'レミン'", json.dumps(pen[1], ensure_ascii=False)).replace("'かん'", json.dumps(kana[0], ensure_ascii=False)).replace("'れみん'", json.dumps(kana[1], ensure_ascii=False)).replace("'会社員（ソフトウェア開発者）'", json.dumps(a.job, ensure_ascii=False)).replace("radio('field_1285260','0')", "radio('field_1285260','%s')" % a.gender)
t = c.new_tab(URL, profile=a.profile); time.sleep(5)
r = c.js_json(t, FILL2 % json.dumps(V, ensure_ascii=False))
if not (r.get('g') and r.get('ai') and r.get('cb')): print('RESULT: FAIL fill', json.dumps(r, ensure_ascii=False)); sys.exit(1)
print('upload', c.upload_file(t, a.txt, selector='input[type=file][name=field_1285251]', idx=0, mime='text/plain')); time.sleep(6)
chk = c.js_json(t, CHECK)
if chk['inv'] or not chk['out'].get('field_1285251_file_upload_id'): print('RESULT: FAIL check', chk['inv']); sys.exit(1)
local = hashlib.sha256(open(a.txt, 'rb').read()).hexdigest()
c.js_json(t, "window.__h=null; const f=document.querySelector('input[type=file][name=field_1285251]').files[0]; f.arrayBuffer().then(b=>crypto.subtle.digest('SHA-256',b)).then(d=>window.__h=[...new Uint8Array(d)].map(x=>x.toString(16).padStart(2,'0')).join('')); return 1")
time.sleep(2)
if c.js_json(t, "return window.__h") != local: print('RESULT: FAIL hash'); sys.exit(1)
c.js_json(t, "document.querySelector('input[type=submit][name=submit]').click(); return 1"); time.sleep(7)
st = c.js_json(t, "return {url:location.href, errs:[...document.querySelectorAll('.invalid-feedback,.error,.text-danger,.alert,.has-error')].filter(e=>e.offsetParent&&e.innerText.trim()).map(e=>e.innerText.trim().slice(0,120))}")
if not st['url'].endswith('/submissions/confirm') or st['errs']: print('RESULT: FAIL confirm', st['errs']); sys.exit(1)
if not a.submit: print('RESULT: READY confirm page tab', t); sys.exit(0)
lock = os.path.join(ROOT, '_radar/jobs', a.contest_id + '.submit.lock')
if not os.path.isdir(lock):
    try: os.mkdir(lock)
    except FileExistsError: pass
if os.path.exists(os.path.join(lock, 'SENT.txt')) or os.path.exists(os.path.join(lock, 'PRESSED.txt')):
    print('RESULT: BLOCKED already pressed/sent'); sys.exit(2)
open(os.path.join(lock, 'PRESSED.txt'), 'w').write(time.strftime('%F %T'))
c.js_json(t, "[...document.querySelectorAll('button,input[type=submit]')].find(b=>b.name==='submitButton').click(); return 1"); time.sleep(10)
u = c.js_json(t, "return location.href")
m = re.search(r'submission_id=(\d+)', u or '')
if not m: print('RESULT: UNCONFIRMED — 다시 누르지 말고 메일(応募受付完了) 확인'); sys.exit(2)
open(os.path.join(lock, 'SENT.txt'), 'w').write(f"SENT {time.strftime('%F %T')} submission_id={m.group(1)} sha256={local}\n")
print('RESULT: SUBMITTED', m.group(1))
