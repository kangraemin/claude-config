#!/usr/bin/env python3
"""[제출] GitHub 저장소를 설정 화면에서 지운다. gh 토큰에 delete_repo 권한이 없을 때 쓴다.
기본은 점검만 하고, --submit 일 때만 지운다. 비공개 저장소만 지운다(--allow-public 없으면 거부).
암호·패스키 확인(sudo) 화면이 나오면 멈추고 BLOCKED.

  github_repo_delete.py owner/repo            # 점검
  github_repo_delete.py owner/repo --submit   # 삭제
"""
import json, subprocess, time
from _common import Blocked, emit, js, parser, poll, run, tab

ap = parser(__doc__, submit=True)
ap.add_argument("repo")
ap.add_argument("--allow-public", action="store_true")
a = ap.parse_args()


def state():
    r = subprocess.run(["gh", "repo", "view", a.repo, "--json", "visibility"], capture_output=True, text=True)
    return json.loads(r.stdout)["visibility"] if r.returncode == 0 else None


BTN = lambda t: f"""const b=[...document.querySelectorAll('button,summary,a')].filter(e=>e.offsetParent!==null&&e.textContent.trim().includes({json.dumps(t)}));"""


def click_text(tid, t):
    """열린 대화상자 안의 단추를 먼저 찾아 누른다."""
    r = js(tid, f"""const d=[...document.querySelectorAll('dialog[open],details[open] details-dialog')].filter(e=>e.getBoundingClientRect().width>0);
const root=d.length?d[d.length-1]:document;
const b=[...root.querySelectorAll('button,summary')].filter(e=>e.textContent.trim().includes({json.dumps(t)})&&!e.disabled);
if(!b.length)return 'NOTFOUND';b[0].click();return 'OK';""")
    return r == "OK"


def main():
    vis = state()
    if vis is None:
        emit({"repo": a.repo}, "NOT_FOUND", "gh로 보이지 않음")
        return
    if vis != "PRIVATE" and not a.allow_public:
        raise Blocked(f"{a.repo}는 {vis}라 지우지 않음")
    with tab(f"https://github.com/{a.repo}/settings", a) as tid:
        if not poll(tid, "return document.body.innerText.includes('Delete this repository')||location.pathname.includes('/login')", 25):
            raise RuntimeError("설정 화면이 안 열림")
        if js(tid, "return location.pathname.includes('/login')"):
            raise Blocked("LOGIN_REQUIRED")
        if not a.submit:
            emit({"repo": a.repo, "visibility": vis}, "DRY_RUN", "삭제 단추 확인, --submit 없어 누르지 않음")
            return
        if not click_text(tid, "Delete this repository"):
            raise RuntimeError("삭제 단추를 못 찾음")
        for t in ("I want to delete this repository", "I have read and understand these effects"):
            if not poll(tid, f"{BTN(t)}return b.length>0", 10):
                raise RuntimeError(f"단계 없음: {t}")
            click_text(tid, t)
            time.sleep(1)
        if not poll(tid, "return !!document.querySelector('input#verification_field')", 10):
            raise RuntimeError("이름 입력칸 없음")
        js(tid, f"""const e=document.querySelector('input#verification_field');
Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,{json.dumps(a.repo)});
e.focus();for(const t of ['input','change'])e.dispatchEvent(new Event(t,{{bubbles:true}}));for(const t of ['keydown','keyup'])e.dispatchEvent(new KeyboardEvent(t,{{bubbles:true,key:'k'}}));return 1""")
        time.sleep(1)
        if not click_text(tid, "Delete this repository"):
            raise RuntimeError("마지막 삭제 단추가 안 켜짐")
        for _ in range(12):
            time.sleep(2)
            if state() is None:
                emit({"repo": a.repo}, "DELETED", "gh로도 안 보임 확인")
                return
            if js(tid, "return location.pathname.includes('/sudo')||document.body.innerText.includes('Confirm access')"):
                raise Blocked("SUDO_REQUIRED: 암호·패스키 확인 화면")
        emit({"repo": a.repo}, "UNCONFIRMED", "눌렀지만 아직 보임, 다시 누르지 말 것")


run(main, a, f"READ ONLY. https://github.com/{a.repo}/settings 를 열어 삭제 단추가 있는지만 보고. 아무것도 지우지 마라.", )
