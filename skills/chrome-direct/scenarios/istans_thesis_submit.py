#!/usr/bin/env python3
"""ISTANS 논문경진대회 웹폼(https://www.istans.or.kr/kor/event/thesis.html) 신청서 제출.

이름·연락처(휴대폰)·이메일 칸을 채우고 첨부(최대 5개)를 올린 뒤 '저장'을 누른다.
기본은 dry-run(채우고 캡처만). --submit 일 때만 저장(confirm 자동 승인)한다.
페이지 흐름: /fileUpload.html(첨부) → /kor/event/insertThesisApplcnt.html(신청) → alert "정상적으로 등록되었습니다." → thesis.html 새로고침.
alert·XHR 결과는 localStorage(__istans_log)에 남겨 새로고침 뒤에 읽는다. 값(이름·번호·메일)은 출력하지 않는다.

사용: python3 istans_thesis_submit.py --info ~/Documents/oguri-works/개인정보-김은미.md --profile "Profile 16" \
        --file a.hwpx --file b.hwpx --file c.hwpx --shot-dir out/ [--submit]
마지막 줄: RESULT: DRYRUN | SUBMITTED | FAIL <이유>
"""
import argparse, json, os, re, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import chromectl as c

URL = "https://www.istans.or.kr/kor/event/thesis.html?board_type_option=read"


def info(path):
    t = open(os.path.expanduser(path), encoding="utf-8").read()
    g = lambda k: re.search(r"^- " + k + r"[^:]*:\s*(.+)$", t, re.M).group(1).strip().strip("`")
    name = g("이름").split(" (")[0].split("(")[0].strip()
    phone = re.sub(r"\D", "", g("휴대"))
    mail = re.search(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", g("이메일")).group(0)
    phone = f"{phone[:3]}-{phone[3:7]}-{phone[7:]}" if len(phone) == 11 else phone
    return name, phone, mail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--info", required=True)
    ap.add_argument("--profile", required=True)
    ap.add_argument("--file", action="append", required=True)
    ap.add_argument("--shot-dir", required=True)
    ap.add_argument("--submit", action="store_true")
    ap.add_argument("--keep-tab", action="store_true")
    a = ap.parse_args()
    if len(a.file) > 5:
        print("RESULT: FAIL 첨부 최대 5개"); return 1
    os.makedirs(a.shot_dir, exist_ok=True)
    name, phone, mail = info(a.info)
    tab = c.new_tab(URL, profile=a.profile, timeout=25)
    try:
        c.wait(tab, sel="#btn_insert", timeout=40)
        # 첨부 칸을 파일 수만큼 늘린다(추가 버튼은 마지막 칸 기준)
        for _ in range(len(a.file) - 1):
            n = c.js_json(tab, "return document.querySelectorAll('.input_file input[type=file]').length")
            c.run_js(tab, f"(() => {{ const b=[...document.querySelectorAll(\"input[id^='btn_AddFile']\")].pop(); b.click(); return 1; }})()")
            time.sleep(0.5)
            n2 = c.js_json(tab, "return document.querySelectorAll('.input_file input[type=file]').length")
            if n2 != n + 1:
                print(f"RESULT: FAIL 첨부 칸 추가 안 됨({n}->{n2})"); return 1
        for i, f in enumerate(a.file):
            r = c.upload_file(tab, os.path.abspath(f), selector=".input_file input[type=file]", idx=i)
            if not str(r).startswith("ok"):
                print(f"RESULT: FAIL 첨부 {i+1} 올리기 실패({r})"); return 1
        c.js_json(tab, f"""
          const set=(n,v)=>{{const e=document.querySelector("input[name='"+n+"']"); e.value=v; e.dispatchEvent(new Event('input',{{bubbles:true}})); e.dispatchEvent(new Event('change',{{bubbles:true}}));}};
          set('applcnt_name',{c.q(name)}); set('applcnt_num',{c.q(phone)}); set('applcnt_mail',{c.q(mail)}); return 1""")
        st = c.js_json(tab, """
          const v=n=>document.querySelector("input[name='"+n+"']").value;
          const files=[...document.querySelectorAll('.input_file input[type=file]')].map(e=>e.files[0]?[e.files[0].name,e.files[0].size]:null);
          return {name:!!v('applcnt_name'),num:/^\\d{3}-\\d{3,4}-\\d{4}$/.test(v('applcnt_num')),mail:v('applcnt_mail').includes('@'),files}""")
        names = [x[0] if x else None for x in st["files"]]
        want = [os.path.basename(f) for f in a.file]
        ok = st["name"] and st["num"] and st["mail"] and names == want
        print("FILLED", json.dumps({"name": st["name"], "num": st["num"], "mail": st["mail"], "files": names}, ensure_ascii=False))
        c.run_js(tab, "document.querySelector('#btn_insert').scrollIntoView({block:'center'}); 1")
        c.shot(tab, os.path.join(a.shot_dir, "before.png"))
        if not ok:
            print("RESULT: FAIL 칸·첨부 확인 안 됨"); return 1
        if not a.submit:
            print("RESULT: DRYRUN"); return 0
        # 페이지 세계에서 confirm/alert/XHR 기록을 걸고 저장 클릭(jQuery 핸들러는 페이지 세계)
        c.run_js(tab, """(() => { localStorage.setItem('__istans_log','[]');
          const s=document.createElement('script'); s.textContent=`(function(){
            const L=m=>{const a=JSON.parse(localStorage.getItem('__istans_log')||'[]'); a.push([Date.now(),m]); localStorage.setItem('__istans_log',JSON.stringify(a));};
            window.confirm=m=>{L('confirm:'+m); return true;}; window.alert=m=>{L('alert:'+m);};
            const o=XMLHttpRequest.prototype.open, sd=XMLHttpRequest.prototype.send;
            XMLHttpRequest.prototype.open=function(m,u){this.__u=u; return o.apply(this,arguments);};
            XMLHttpRequest.prototype.send=function(){this.addEventListener('loadend',()=>L('xhr:'+this.__u+' '+this.status+' '+String(this.responseText||'').slice(0,200))); return sd.apply(this,arguments);};
            document.querySelector('#btn_insert').click();
          })();`; document.documentElement.appendChild(s); return 1; })()""")
        log = []
        for _ in range(90):
            time.sleep(2)
            try:
                raw = c.run_js(tab, "localStorage.getItem('__istans_log')||'[]'")
                log = json.loads(raw)
            except Exception:
                continue
            if any(m.startswith("alert:") for _t, m in log):
                break
        time.sleep(3)
        json.dump(log, open(os.path.join(a.shot_dir, "submit_log.json"), "w"), ensure_ascii=False, indent=1)
        for t, m in log:
            print("LOG", time.strftime("%H:%M:%S", time.localtime(t / 1000)), m[:160])
        try:
            c.shot(tab, os.path.join(a.shot_dir, "after.png"))
        except Exception as e:
            print("WARN after shot", e)
        good = any("정상적으로 등록되었습니다" in m for _t, m in log) and any("insertThesisApplcnt" in m and " 200 " in m for _t, m in log)
        print("RESULT:", "SUBMITTED" if good else "FAIL 등록 확인 안 됨(재제출 금지 — 로그·주최 확인)")
        return 0 if good else 1
    finally:
        if not a.keep_tab:
            try: c.close_tab(tab)
            except Exception: pass


if __name__ == "__main__":
    sys.exit(main())
