#!/usr/bin/env python3
"""정부24 병적증명서(국문, 복무를 마친 사람, 용도 기타, 본인출력) 신청 → JPG/PDF 저장.

  1) gov24_status.py --match 병적 --wait 280      # 로그인(카카오 간편인증 1번 승인)
  2) gov24_byeongjeok.py --out ~/Documents/oguri-works/증명서/병적증명서-YYYYMMDD.jpg
     → 신청서 채우고 '신청하기' → 목록(처리완료) → gov24_status.py --print 로 저장
- 2026-11-16 첫 성공. CappBizCD=13000000016, 폼 AA040_std_form.
- 함정: 복무분야·복무계급 '미기재'를 누르면 alert()가 뜨고 Apple 이벤트 JS가 멈춘다 → 먼저 window.alert/confirm 을 덮는다.
  이미 떴으면 System Events로 'www.gov.kr 내용:' 창의 '확인' 버튼 좌표를 cliclick.
- 군별·역종·계급·병과·전역사유·군번 라디오(…_yn)는 기본 미선택이라 안 고르면 신청하기가 조용히 안 넘어간다.
- 뷰어 캔버스 폭이 1488(초본·신고증은 1490)이라 폭 >1000 으로 고른다.
- 휴대폰·주소(서울 동대문구)는 개인정보.md '## 대표자'에서 읽고 출력하지 않는다.
마지막 줄: RESULT: OK <경로> | FAIL <이유>
"""
import argparse, glob, os, re, subprocess, sys, time

sys.path.insert(0, os.path.expanduser("~/.claude/skills/chrome-direct"))
import chromectl as c  # noqa: E402

FORM = "https://www.gov.kr/mw/AA040OfferMainFrm.do?capp_biz_cd=13000000016&HighCtgCD=-&FAX_TYPE=B&img=02&selectedSeq="
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--profile", default="Profile 1")
ap.add_argument("--purpose", default="기타")
ap.add_argument("--sigungu", default="동대문")
a = ap.parse_args()


def result(s, n=""):
    print(f"RESULT: {s} {n}".rstrip()); sys.exit(0 if s == "OK" else 1)


def phone():
    txt = open(sorted(glob.glob(os.path.expanduser("~/Documents/*/개인정보.md")))[0], encoding="utf-8").read()
    m = re.search(r"^##\s*대표자\s*$(.*?)(?=^##\s|\Z)", txt, re.S | re.M)
    return re.search(r"(01\d)-(\d{3,4})-(\d{4})", m.group(1) if m else txt).groups()


def main():
    t = c.new_tab(FORM, a.profile)
    for _ in range(30):
        time.sleep(1)
        try:
            if c.js_json(t, "return !!document.getElementById('btn_end')"):
                break
        except Exception:
            pass
    else:
        result("FAIL", "신청서가 안 열림(로그인부터: gov24_status.py --match 병적 --wait 280)")
    p = phone()
    c.js_json(t, "window.alert=m=>{(window.__al=window.__al||[]).push(m)};window.confirm=m=>true;return 1")
    c.js_json(t, f"""const S=(e,v)=>{{e.focus();Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,v);for(const k of ['input','change','keyup','blur'])e.dispatchEvent(new Event(k,{{bubbles:true}}));}};
      const q=s=>document.getElementById(s); const P='병적증명신청서_IN-병적증명신청서_온라인신청_';
      if(!q('allAgree').checked)q('allAgree').click();
      ['svcUseStplatChk','lndvdlInfoColctUseAgreChk','lndvdlInfoThptyProvdAgreChk'].forEach(i=>{{if(!q(i).checked)q(i).click()}});
      S(q(P+'인적사항_휴대전화번호_앞번호'),{p[0]!r});S(q(P+'인적사항_휴대전화번호_중간번호'),{p[1]!r});S(q(P+'인적사항_휴대전화번호_뒷번호'),{p[2]!r});
      const sd=q('selectSido');sd.value=[...sd.options].find(o=>o.text.trim()=='서울특별시').value;sd.dispatchEvent(new Event('change',{{bubbles:true}}));
      const u=q(P+'용도_.코드');u.value=[...u.options].find(o=>o.text.trim()=={a.purpose!r}).value;u.dispatchEvent(new Event('change',{{bubbles:true}}));
      q('pil_gbcd').click();q('langGbn01').click();q('chk01').click();
      ['gbgjsincheong_y','yggjsincheong_y','gggjsincheong_y','bgtggjsincheong_y','bmbygjsincheong_n','bmgggjsincheong_n','ssngjsincheong_y','jygbgjsincheong_y'].forEach(i=>q(i).click());
      return 1""")
    time.sleep(2)
    r = c.js_json(t, f"""const s=document.getElementById('selectSigungu');const o=[...s.options].find(o=>o.text.includes({a.sigungu!r}));
      if(!o)return 'NOSIGUNGU';s.value=o.value;s.dispatchEvent(new Event('change',{{bubbles:true}}));return 'OK'""")
    if r != "OK":
        result("FAIL", r)
    c.js_json(t, "setTimeout(()=>document.getElementById('btn_end').click(),50);return 1")
    for _ in range(30):
        time.sleep(2)
        try:
            if "mbrAplySrvcList" in c.js_json(t, "return location.href"):
                break
        except Exception:
            pass
    else:
        al = c.js_json(t, "return (window.__al||[]).join(' / ')")
        result("FAIL", f"신청하기 뒤 목록으로 안 넘어감 {al[:150]}")
    c.close_tab(t)
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "gov24_status.py"),
                        "--match", "병적", "--print", a.out], capture_output=True, text=True)
    print(r.stdout[-400:])
    if "RESULT: OK" not in r.stdout or not os.path.exists(os.path.expanduser(a.out)):
        result("FAIL", "출력 실패 — gov24_status.py --match 병적 --print 로 다시")
    pdf = os.path.splitext(os.path.expanduser(a.out))[0] + ".pdf"
    subprocess.run(["sips", "-s", "format", "pdf", os.path.expanduser(a.out), "--out", pdf], capture_output=True)
    result("OK", f"{a.out} {pdf}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        result("FAIL", f"{type(e).__name__}: {str(e)[:200]}")
