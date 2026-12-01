#!/usr/bin/env python3
"""[제출] Cloudflare Workers Builds: 워커 빌드 환경변수를 넣는다(로그인된 대시보드 세션의 /api/v4).
값은 지금 셸 환경변수에서 읽어 비밀값으로 넣는다(화면·출력에 안 찍는다).

  source .env.local && cf_workers_build_env.py mukmap MUKMAP_CF_TOKEN MUKMAP_CF_ACCOUNT            # 지금 있는 이름만 출력
  source .env.local && cf_workers_build_env.py mukmap MUKMAP_CF_TOKEN MUKMAP_CF_ACCOUNT --submit   # 넣는다
tmux -L gh 창에서 돌린다. 2026-11-25 mukmap D1 이전 때 빌드가 D1 REST를 쓰게 하려고 만들었다.
"""
import os
import json, time
from _common import Blocked, emit, parser, run, tab
import chromectl as c

ap = parser(__doc__, submit=True)
ap.add_argument("worker")
ap.add_argument("names", nargs="+")
ap.add_argument("--account", default="c023da92383ce204b357f6f18b86eb86")
ap.add_argument("--email", default="remin1994@gmail.com")
a = ap.parse_args()


# cf_pages_domain.py와 같은 대시보드 API 도우미
def api(tid, method, path, body=None):
    b = "undefined" if body is None else json.dumps(json.dumps(body))
    c.run_js(tid, f"""window.__r=null;fetch('/api/v4{path}',{{method:'{method}',credentials:'include',
      headers:{{'content-type':'application/json','x-cross-site-security':'dash'}},body:{b}}})
      .then(r=>r.text().then(x=>window.__r=r.status+' '+x)).catch(e=>window.__r='ERR '+e);1""")
    for _ in range(60):
        time.sleep(1)
        r = c.run_js(tid, "window.__r")
        if r and r not in ("null", "missing value"):
            st, _, txt = r.partition(" ")
            return int(st) if st.isdigit() else 0, (json.loads(txt) if txt.startswith("{") else txt)
    raise RuntimeError(f"api timeout {path}")


def login(tid):
    if "/login" not in c.run_js(tid, "location.href"):
        return
    c.fill(tid, "input[name=email],input[type=email]", a.email)
    c.fill(tid, "input[name=password],input[type=password]", c.secret("CLOUDFLARE_PASSWORD"))
    c.click(tid, "button[type=submit]"); time.sleep(12)
    if "two-factor-interstitial" in c.run_js(tid, "location.href"):
        c.rclick(tid, text="Skip for now"); time.sleep(8)
    if "/login" in c.run_js(tid, "location.href"):
        raise Blocked("LOGIN_FAILED (캡차·2단계 인증?)")




def main():
    vals = {n: os.environ.get(n) for n in a.names}
    miss = [n for n, v in vals.items() if not v]
    if miss:
        raise Blocked(f"NO_ENV {' '.join(miss)}")
    with tab(f"https://dash.cloudflare.com/{a.account}/workers-and-pages", a) as tid:
        time.sleep(8); login(tid)
        _, sr = api(tid, "GET", f"/accounts/{a.account}/workers/scripts")
        tag = next((x.get("tag") for x in sr.get("result") or [] if x["id"] == a.worker), None)
        if not tag:
            raise Blocked(f"NO_WORKER {a.worker}")
        st, r = api(tid, "GET", f"/accounts/{a.account}/builds/workers/{tag}/triggers")
        if st != 200:
            raise RuntimeError(f"triggers {st} {r}")
        out = []
        for t in r.get("result") or []:
            u = t["trigger_uuid"]
            _, ev = api(tid, "GET", f"/accounts/{a.account}/builds/triggers/{u}/environment_variables")
            have = sorted((ev.get("result") or {}).keys()) if isinstance(ev, dict) else []
            row = {"uuid": u, "branch": t.get("branch_includes"), "have": have}
            if a.submit:
                st2, r2 = api(tid, "PATCH", f"/accounts/{a.account}/builds/triggers/{u}/environment_variables",
                              {n: {"value": v, "is_secret": True} for n, v in vals.items()})
                if st2 != 200:
                    raise RuntimeError(f"patch {st2} {str(r2)[:300]}")
                row["after"] = sorted((r2.get("result") or {}).keys())
            out.append(row)
        if not out:
            raise Blocked("NO_TRIGGER")
        emit({"triggers": out}, "SUBMITTED" if a.submit else "DRY_RUN", f"{a.worker} {' '.join(a.names)}")


run(main, a, f"Cloudflare 대시보드 워커 {a.worker} Settings > Build > Variables and secrets에 {' '.join(a.names)}를 비밀값으로 넣는다. 다른 설정은 건드리지 않는다.")
