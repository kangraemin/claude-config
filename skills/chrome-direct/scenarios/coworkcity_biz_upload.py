"""코워크시티 마이페이지 > 내 계약 > 사업자등록증 OCR 업로드 (2026-10-23 실제로 돈 순서).
사용: python3 coworkcity_biz_upload.py [--pdf ~/Downloads/oguri-biz/사업자등록증.pdf] [--unit 가29] [--proof out.png]
구글 로그인 세션이 있는 Profile 1 새 탭. PDF를 input[type=file](DataTransfer)에 넣으면 OCR 스캔 팝업(사업자번호·상호)이 뜨고 '확인'을 누르면 등록됨.
"""
import sys,os,time,json,base64,argparse
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chromectl as c
M='coworkcity.co.kr'
ap=argparse.ArgumentParser();ap.add_argument('--pdf',default='~/Downloads/oguri-biz/사업자등록증.pdf');ap.add_argument('--unit',default='가29');ap.add_argument('--proof');a=ap.parse_args()
c.new_tab('https://www.coworkcity.co.kr/user/contracts');time.sleep(6)
try:
    if 'user/contracts' not in c.js_json(M,'return location.href'):
        print('RESULT: BLOCKED login'); sys.exit(2)
    if c.js_json(M,'const r=[...document.querySelectorAll("tr")].find(x=>x.innerText.includes(%s));if(!r)return "NF";r.click();return "ok"'%json.dumps(a.unit))!='ok':
        print('RESULT: BLOCKED unit not found'); sys.exit(2)
    time.sleep(4)
    c.js_json(M,'const b=[...document.querySelectorAll("button")].find(b=>b.innerText.trim()=="OCR 업로드"||b.innerText.trim()=="OCR 재업로드");if(!b)return "NF";b.click();return "ok"');time.sleep(3)
    b64=base64.b64encode(open(os.path.expanduser(a.pdf),'rb').read()).decode()
    c.js_json(M,'const fs=[...document.querySelectorAll("input[type=file]")];const f=fs[fs.length-1];const bin=atob(%s);const u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);const dt=new DataTransfer();dt.items.add(new File([u],"사업자등록증.pdf",{type:"application/pdf"}));f.files=dt.files;f.dispatchEvent(new Event("change",{bubbles:true}));return "ok"'%json.dumps(b64),timeout=60)
    time.sleep(8)
    r=c.js_json(M,'const d=[...document.querySelectorAll("[role=dialog]")].pop();const b=[...d.querySelectorAll("button")].find(b=>b.innerText.trim()=="확인");if(!b)return "NOCONFIRM";b.click();return "ok"')
    if r!='ok': print('RESULT: FAILED no scan dialog'); sys.exit(1)
    time.sleep(5)
    t=c.js_json(M,'const t=document.body.innerText;const i=t.indexOf("사업자 정보");return t.slice(i,i+120).replace(/\\s+/g," ")')
    if a.proof: c.shot(M,a.proof)
    print(t); print('RESULT: OK' if 'OCR 재업로드' in t else 'RESULT: UNCONFIRMED')
finally:
    c.close_tab(M)
