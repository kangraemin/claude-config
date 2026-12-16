"""라우드소싱 콘테스트 공지·댓글 읽기 (12/16 '새로운 공지 사항이 등록' 문자 확인용).
사용: python3 loud_notice.py <contest_no>
공지 탭(/comment)과 개요 페이지 본문 텍스트를 읽어 RESULT 줄에 JSON으로 낸다. 아무것도 누르지 않는다."""
import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as cm  # noqa: E402
from _common import c  # noqa: E402

def main():
    ap = cm.parser("라우드 공지 읽기")
    ap.add_argument("contest_no")
    a = ap.parse_args()
    out = {}
    for key, path in (("notice", "comment"), ("main", "")):
        url = f"https://www.loud.kr/contest/view/{a.contest_no}/{path}".rstrip("/")
        with cm.tab(url, a) as t:
            time.sleep(7)
            out[key] = c.js_json(t, 'return (document.querySelector("main")||document.body).innerText.slice(0,6000)', 30)
    print("RESULT:", json.dumps(out, ensure_ascii=False))

if __name__ == "__main__":
    main()
