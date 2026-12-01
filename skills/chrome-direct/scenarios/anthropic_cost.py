"""Claude 콘솔 비용(platform.claude.com/cost)에서 일별×모델 표를 텍스트로 뽑는다.
사용: anthropic_cost.py [--api-key-id apikey_xxx]   (키 필터는 url의 api_key= 파라미터)
'일일 토큰 비용' 카드의 role=radio '테이블' 토글을 눌러야 innerText로 표가 나온다(차트는 텍스트 없음).
"""
import sys, time
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from _common import js, parser, tab
ap = parser("anthropic_cost"); ap.add_argument("--api-key-id", default=""); a = ap.parse_args()
url = "https://platform.claude.com/cost?group_by=model" + (f"&api_key={a.api_key_id}" if a.api_key_id else "")
P = "const p=(e)=>{for(const t of ['pointerdown','mousedown','pointerup','mouseup','click'])e.dispatchEvent(new MouseEvent(t,{bubbles:true}))};"
with tab(url, a) as tid:
    time.sleep(10)
    js(tid, P + "const r=[...document.querySelectorAll('[role=radio],[role=tab],input[type=radio]')];if(r.length>=2)p(r[r.length-1]);return 'ok'")
    time.sleep(4)
    print(js(tid, "return (document.body.innerText.split('일일 토큰 비용')[1]||'').slice(0,8000)"))
